from collections import defaultdict
from typing import Any

from pydantic import BaseModel, Field

from packages.ingestion.models import SchedulingInput
from packages.optimization.validation.contracts import (
    ConstraintViolation,
    OptimizationRequest,
    OptimizationResponse,
    ProblemType,
    SolverStatus,
)


class DiagnosticReport(BaseModel):
    """Deterministic post-solve diagnostic summary grounded in solver output."""

    problem_type: ProblemType
    solver_status: SolverStatus
    is_feasible: bool
    has_solution: bool
    objective_name: str | None = None
    objective_value: float | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    violations: list[ConstraintViolation] = Field(default_factory=list)
    infeasibility_reasons: list[str] = Field(default_factory=list)
    summary_points: list[str] = Field(default_factory=list)


def _diagnose_scheduling_solution(
    scheduling_input: SchedulingInput,
    solution: dict[str, Any],
) -> tuple[dict[str, Any], list[ConstraintViolation], list[str]]:
    assignments = solution.get("assignments", [])
    violations: list[ConstraintViolation] = []
    summary_points: list[str] = []

    job_lookup = {job.id: job for job in scheduling_input.jobs}
    operation_lookup = {
        (job.id, op.id): op
        for job in scheduling_input.jobs
        for op in job.operations
    }
    machine_lookup = {machine.id: machine for machine in scheduling_input.machines}
    machine_busy: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    job_completion: dict[str, int] = {}
    assigned_by_key: dict[tuple[str, str], tuple[str, int, int]] = {}

    for item in assignments:
        job_id = str(item.get("job_id", ""))
        op_id = str(item.get("operation_id", ""))
        machine_id = str(item.get("machine_id") or item.get("machine", ""))
        start = item.get("start")
        end = item.get("end")

        if not isinstance(start, int) or not isinstance(end, int) or end <= start:
            violations.append(
                ConstraintViolation(
                    constraint_type="processing_duration",
                    message=f"Invalid time interval [{start}, {end}) for {job_id}:{op_id}.",
                    entity_id=f"{job_id}:{op_id}",
                )
            )
            continue

        assigned_by_key[(job_id, op_id)] = (machine_id, start, end)
        machine_busy[machine_id].append((start, end, f"{job_id}:{op_id}"))
        job_completion[job_id] = max(job_completion.get(job_id, 0), end)

        if scheduling_input.horizon is not None and end > scheduling_input.horizon:
            violations.append(
                ConstraintViolation(
                    constraint_type="planning_horizon",
                    message=(
                        f"Operation {job_id}:{op_id} ends at {end}, "
                        f"exceeding horizon {scheduling_input.horizon}."
                    ),
                    entity_id=f"{job_id}:{op_id}",
                )
            )

        operation = operation_lookup.get((job_id, op_id))
        if operation and operation.choices:
            choice = next((c for c in operation.choices if c.machine == machine_id), None)
            if choice is None:
                violations.append(
                    ConstraintViolation(
                        constraint_type="machine_eligibility",
                        message=f"Machine '{machine_id}' is not eligible for {job_id}:{op_id}.",
                        entity_id=f"{job_id}:{op_id}",
                    )
                )
            elif (end - start) != choice.duration:
                violations.append(
                    ConstraintViolation(
                        constraint_type="processing_duration",
                        message=(
                            f"Duration {end - start} for {job_id}:{op_id} on {machine_id} "
                            f"does not match {choice.duration}."
                        ),
                        entity_id=f"{job_id}:{op_id}",
                    )
                )

        job = job_lookup.get(job_id)
        if job:
            if job.release is not None and start < job.release:
                violations.append(
                    ConstraintViolation(
                        constraint_type="job_availability",
                        message=f"Operation {job_id}:{op_id} starts at {start} before release {job.release}.",
                        entity_id=job_id,
                    )
                )
            if job.deadline is not None and end > job.deadline:
                violations.append(
                    ConstraintViolation(
                        constraint_type="contractual_deadline",
                        message=f"Operation {job_id}:{op_id} ends at {end} after deadline {job.deadline}.",
                        entity_id=job_id,
                    )
                )

        machine = machine_lookup.get(machine_id)
        if machine:
            for outage in machine.outages:
                if start < outage.end and outage.start < end:
                    violations.append(
                        ConstraintViolation(
                            constraint_type="machine_maintenance",
                            message=(
                                f"Operation {job_id}:{op_id} on {machine_id} "
                                f"[{start}, {end}) overlaps outage [{outage.start}, {outage.end})."
                            ),
                            entity_id=machine_id,
                        )
                    )

    # Check frozen assignments were respected
    for frozen in scheduling_input.frozen:
        if ":" in frozen.operation:
            f_job, f_op = frozen.operation.split(":", 1)
            assigned = assigned_by_key.get((f_job, f_op))
            if assigned != (frozen.machine, frozen.start, frozen.end):
                violations.append(
                    ConstraintViolation(
                        constraint_type="frozen_assignment",
                        message=(
                            f"Frozen assignment {frozen.operation} on {frozen.machine} "
                            f"[{frozen.start}, {frozen.end}) was not respected (got {assigned})."
                        ),
                        entity_id=frozen.operation,
                    )
                )

    # Check machine non-overlap
    for machine_id, intervals in machine_busy.items():
        ordered = sorted(intervals, key=lambda x: (x[0], x[1]))
        for idx in range(len(ordered) - 1):
            cur_start, cur_end, cur_op = ordered[idx]
            nxt_start, nxt_end, nxt_op = ordered[idx + 1]
            if cur_end > nxt_start:
                violations.append(
                    ConstraintViolation(
                        constraint_type="machine_non_overlap",
                        message=(
                            f"Machine {machine_id} has overlapping operations "
                            f"{cur_op} [{cur_start}, {cur_end}) and {nxt_op} [{nxt_start}, {nxt_end})."
                        ),
                        entity_id=machine_id,
                    )
                )

    makespan = max(job_completion.values(), default=0)
    tardy_jobs = [
        job_id
        for job_id, completion in job_completion.items()
        if job_id in job_lookup
        and job_lookup[job_id].due is not None
        and completion > job_lookup[job_id].due
    ]
    horizon = scheduling_input.horizon or max(makespan, 1)
    utilization = {
        machine_id: round(sum(end - start for start, end, _ in machine_busy[machine_id]) / horizon, 4)
        for machine_id in machine_lookup
    }

    metrics = {
        "assigned_operations": len(assignments),
        "makespan": solution.get("makespan", makespan),
        "job_completion_times": job_completion,
        "tardy_jobs": tardy_jobs,
        "machine_utilization": utilization,
    }
    summary_points.append(
        f"Scheduled {len(assignments)} operation(s) across {len(machine_lookup)} machine(s) with makespan {metrics['makespan']}."
    )
    if tardy_jobs:
        summary_points.append(f"Tardy jobs relative to preferred due dates: {tardy_jobs}.")
    if violations:
        summary_points.append(f"Detected {len(violations)} constraint violation(s) in solver output.")

    return metrics, violations, summary_points


def diagnose_optimization_result(
    request: OptimizationRequest,
    response: OptimizationResponse,
) -> DiagnosticReport:
    """
    Inspect the optimization engine's response and produce deterministic diagnostics.
    """
    violations = list(response.violations)
    infeasibility_reasons = list(response.infeasibility_reasons)
    summary_points: list[str] = []
    metrics: dict[str, Any] = {}

    if response.status == "not_implemented":
        summary_points.append(
            response.error_message
            or "Optimization engine solver is not implemented yet; no solution was computed."
        )
        return DiagnosticReport(
            problem_type=response.problem_type,
            solver_status=response.status,
            is_feasible=False,
            has_solution=False,
            objective_name=response.objective_name or request.objective,
            objective_value=None,
            metrics=metrics,
            violations=violations,
            infeasibility_reasons=infeasibility_reasons,
            summary_points=summary_points,
        )

    if response.status in ("infeasible", "invalid_input", "error"):
        if response.error_message:
            summary_points.append(response.error_message)
        for reason in infeasibility_reasons:
            summary_points.append(f"Infeasibility reason: {reason}")
        if not summary_points:
            summary_points.append(f"Optimization ended with status '{response.status}'.")
        return DiagnosticReport(
            problem_type=response.problem_type,
            solver_status=response.status,
            is_feasible=False,
            has_solution=False,
            objective_name=response.objective_name or request.objective,
            objective_value=response.objective_value,
            metrics=metrics,
            violations=violations,
            infeasibility_reasons=infeasibility_reasons,
            summary_points=summary_points,
        )

    has_solution = response.solution is not None
    if has_solution and response.problem_type == "scheduling":
        scheduling_input = (
            request.input_data
            if isinstance(request.input_data, SchedulingInput)
            else SchedulingInput.model_validate(request.input_data)
        )
        metrics, detected_violations, sched_points = _diagnose_scheduling_solution(
            scheduling_input,
            response.solution or {},
        )
        violations.extend(detected_violations)
        summary_points.extend(sched_points)
    elif has_solution:
        metrics = {
            "solution_keys": sorted((response.solution or {}).keys()),
        }
        summary_points.append(
            f"Optimization finished with status '{response.status}' and objective value {response.objective_value}."
        )

    return DiagnosticReport(
        problem_type=response.problem_type,
        solver_status=response.status,
        is_feasible=has_solution and len(violations) == 0,
        has_solution=has_solution,
        objective_name=response.objective_name or request.objective,
        objective_value=response.objective_value,
        metrics=metrics,
        violations=violations,
        infeasibility_reasons=infeasibility_reasons,
        summary_points=summary_points,
    )
