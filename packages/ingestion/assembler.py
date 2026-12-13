
from typing import Any

from packages.ingestion.models import (
    Machine,
    Outage,
    Job,
    Operation,
    MachineChoice
)

def assemble_machines(
    machine_rows: list[dict[str, Any]],
    outage_rows: list[dict[str, Any]]
) -> list[Machine]:
    """
    Combine machines.csv and outages.csv into Machine objects.
    """

    machines = {}

    # Read machine records
    for row_number, row in enumerate(machine_rows, start=2):
        machine_id = row.get("machine_code", "").strip()

        if not machine_id:
            raise ValueError(
                f"machines.csv row {row_number}: machine_code is required."
            )

        if machine_id in machines:
            raise ValueError(
                f"Duplicate machine_code found: {machine_id}"
            )

        machines[machine_id] = Machine(id=machine_id)

    # Attach outages to their machines
    for row_number, row in enumerate(outage_rows, start=2):
        machine_id = row.get("machine_code", "").strip()

        if machine_id not in machines:
            raise ValueError(
                f"outages.csv row {row_number}: "
                f"Unknown machine_code '{machine_id}'."
            )

        try:
            start = int(row["downtime_start"])
            end = int(row["downtime_end"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(
                f"outages.csv row {row_number}: "
                "downtime_start and downtime_end must be integers."
            )

        if start < 0 or end <= start:
            raise ValueError(
                f"outages.csv row {row_number}: "
                "Invalid outage time range."
            )

        machines[machine_id].outages.append(
            Outage(start=start, end=end)
        )

    return list(machines.values())

def assemble_jobs(
    job_rows: list[dict[str, Any]],
    operation_rows: list[dict[str, Any]]
) -> list[Job]:
    """
    Combine jobs.csv and operations.csv into nested Job objects.
    """

    jobs = {}

    # Create jobs
    for row_number, row in enumerate(job_rows, start=2):
        job_id = row.get("job_id", "").strip()

        if not job_id:
            raise ValueError(
                f"jobs.csv row {row_number}: job_id is required."
            )

        if job_id in jobs:
            raise ValueError(
                f"Duplicate job_id found: {job_id}"
            )

        try:
            jobs[job_id] = Job(
                id=job_id,
                release=int(row["release_time"])
                if row.get("release_time", "").strip() else None,

                due=int(row["due_date"])
                if row.get("due_date", "").strip() else None,

                deadline=int(row["deadline"])
                if row.get("deadline", "").strip() else None,

                weight=float(row["job_priority"])
                if row.get("job_priority", "").strip() else None,

                return_minutes=int(row["return_duration"])
                if row.get("return_duration", "").strip() else None
            )

        except ValueError:
            raise ValueError(
                f"jobs.csv row {row_number}: Invalid numeric job value."
            )

    # Attach operations to their jobs
    seen_operations = set()

    for row_number, row in enumerate(operation_rows, start=2):
        job_id = row.get("job_id", "").strip()
        operation_id = row.get("operation_id", "").strip()

        if job_id not in jobs:
            raise ValueError(
                f"operations.csv row {row_number}: "
                f"Unknown job_id '{job_id}'."
            )

        if not operation_id:
            raise ValueError(
                f"operations.csv row {row_number}: "
                "operation_id is required."
            )

        operation_key = (job_id, operation_id)

        if operation_key in seen_operations:
            raise ValueError(
                f"Duplicate operation_id '{operation_id}' "
                f"for job '{job_id}'."
            )

        seen_operations.add(operation_key)

        jobs[job_id].operations.append(
            Operation(id=operation_id)
        )

    return list(jobs.values())


def assemble_choices(
    jobs: list[Job],
    machine_rows: list[dict[str, Any]],
    choice_rows: list[dict[str, Any]]
) -> None:
    """
    Attach eligible machine choices to their corresponding operations.
    """

    # Collect all valid machine IDs
    machine_ids = {
        row.get("machine_code", "").strip()
        for row in machine_rows
    }

    # Create a lookup for jobs and operations
    operation_lookup = {}

    for job in jobs:
        for operation in job.operations:
            operation_key = (job.id, operation.id)
            operation_lookup[operation_key] = operation

    # Attach choices
    for row_number, row in enumerate(choice_rows, start=2):
        job_id = row.get("job_id", "").strip()
        operation_id = row.get("operation_id", "").strip()
        machine_id = row.get("eligible_machine", "").strip()

        if not job_id or not operation_id or not machine_id:
            raise ValueError(
                f"choices.csv row {row_number}: "
                "job_id, operation_id and eligible_machine are required."
            )

        operation_key = (job_id, operation_id)

        if operation_key not in operation_lookup:
            raise ValueError(
                f"choices.csv row {row_number}: "
                f"Unknown operation '{operation_id}' "
                f"for job '{job_id}'."
            )

        if machine_id not in machine_ids:
            raise ValueError(
                f"choices.csv row {row_number}: "
                f"Unknown machine '{machine_id}'."
            )

        try:
            duration = int(row["processing_time"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(
                f"choices.csv row {row_number}: "
                "processing_time must be an integer."
            )

        if duration <= 0:
            raise ValueError(
                f"choices.csv row {row_number}: "
                "processing_time must be greater than zero."
            )

        operation = operation_lookup[operation_key]

        if any(
            choice.machine == machine_id
            for choice in operation.choices
        ):
            raise ValueError(
                f"Duplicate machine choice '{machine_id}' "
                f"for operation '{operation_id}'."
            )

        operation.choices.append(
            MachineChoice(
                machine=machine_id,
                duration=duration
            )
        )