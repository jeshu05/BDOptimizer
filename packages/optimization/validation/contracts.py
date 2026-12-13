from typing import Any, Literal

from pydantic import BaseModel, Field

from packages.agents.extraction.models import RuleProposal
from packages.agents.requirements.agent import check_requirements
from packages.agents.requirements.models import RequirementsResult
from packages.ingestion.models import SchedulingInput

ProblemType = Literal["allocation", "inventory", "routing", "scheduling"]

SolverStatus = Literal[
    "optimal",
    "feasible",
    "infeasible",
    "invalid_input",
    "error",
    "not_implemented",
]


class ConstraintViolation(BaseModel):
    """Structured constraint violation reported by the solver or post-solve diagnostics."""

    constraint_type: str
    message: str
    entity_id: str | None = None


class OptimizationRequest(BaseModel):
    """
    Documented contract passed from the Planning/Coordination layer
    to the optimization engine.
    """

    problem_type: ProblemType
    objective: str | None = None
    input_data: SchedulingInput | dict[str, Any]
    extracted_rules: list[RuleProposal] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)

    def as_engine_dict(self) -> dict[str, Any]:
        """Serialize input_data to a plain dictionary matching the engine schema."""
        if isinstance(self.input_data, SchedulingInput):
            return self.input_data.model_dump()
        return dict(self.input_data)


class OptimizationResponse(BaseModel):
    """
    Documented contract returned by the optimization engine to Planning,
    Diagnostics, and the Analyst result interpreter.
    """

    problem_type: ProblemType
    status: SolverStatus
    objective_name: str | None = None
    objective_value: float | None = None
    solution: dict[str, Any] | None = None
    violations: list[ConstraintViolation] = Field(default_factory=list)
    infeasibility_reasons: list[str] = Field(default_factory=list)
    error_message: str | None = None
    solver_metadata: dict[str, Any] = Field(default_factory=dict)


def validate_optimization_request(request: OptimizationRequest) -> RequirementsResult:
    """
    Validate an OptimizationRequest payload against the Requirements Agent's
    engine schema definitions before dispatching to the optimization engine.
    """
    payload = request.as_engine_dict()
    if request.objective and "objective" not in payload:
        payload["objective"] = request.objective

    result = check_requirements(
        problem_type=request.problem_type,
        available_data=payload,
    )

    if isinstance(request.input_data, SchedulingInput):
        invalid_fields = list(result.invalid_fields)
        if request.input_data.horizon is None or request.input_data.horizon <= 0:
            invalid_fields.append("horizon must be a positive integer.")
        for job in request.input_data.jobs:
            for op in job.operations:
                if not op.choices:
                    invalid_fields.append(
                        f"Job '{job.id}' operation '{op.id}' has no eligible machine choices."
                    )
        if invalid_fields != result.invalid_fields:
            questions = list(result.clarification_questions)
            questions.extend(f"Please correct: {field}" for field in invalid_fields if field not in result.invalid_fields)
            return RequirementsResult(
                problem_type=result.problem_type,
                is_complete=not result.missing_fields and not invalid_fields,
                missing_fields=result.missing_fields,
                invalid_fields=invalid_fields,
                clarification_questions=questions,
                status="invalid_data",
            )

    return result
