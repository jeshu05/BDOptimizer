
import pytest

from packages.ingestion.assembler import (
    assemble_machines,
    assemble_jobs
)

# MACHINE TESTS

def test_assemble_machines_with_outages():
    machine_rows = [
        {"machine_code": "M-01"},
        {"machine_code": "M-02"}
    ]

    outage_rows = [
        {
            "machine_code": "M-01",
            "downtime_start": "10",
            "downtime_end": "20"
        }
    ]

    machines = assemble_machines(machine_rows, outage_rows)

    assert len(machines) == 2
    assert machines[0].id == "M-01"
    assert len(machines[0].outages) == 1
    assert machines[0].outages[0].start == 10
    assert machines[0].outages[0].end == 20
    assert machines[1].outages == []

def test_reject_unknown_machine_in_outage():
    machine_rows = [
        {"machine_code": "M-01"}
    ]

    outage_rows = [
        {
            "machine_code": "M-99",
            "downtime_start": "10",
            "downtime_end": "20"
        }
    ]

    with pytest.raises(ValueError, match="Unknown machine_code"):
        assemble_machines(machine_rows, outage_rows)

def test_reject_duplicate_machine_ids():
    machine_rows = [
        {"machine_code": "M-01"},
        {"machine_code": "M-01"}
    ]

    with pytest.raises(ValueError, match="Duplicate machine_code"):
        assemble_machines(machine_rows, [])

# JOB AND OPERATION TESTS

def test_assemble_jobs_with_operations():
    job_rows = [
        {
            "job_id": "J-01",
            "release_time": "0",
            "due_date": "50",
            "deadline": "60",
            "job_priority": "2",
            "return_duration": ""
        },
        {
            "job_id": "J-02",
            "release_time": "",
            "due_date": "",
            "deadline": "",
            "job_priority": "",
            "return_duration": ""
        }
    ]

    operation_rows = [
        {"job_id": "J-01", "operation_id": "OP-01"},
        {"job_id": "J-01", "operation_id": "OP-02"},
        {"job_id": "J-02", "operation_id": "OP-01"}
    ]

    jobs = assemble_jobs(job_rows, operation_rows)

    assert len(jobs) == 2

    assert jobs[0].id == "J-01"
    assert jobs[0].release == 0
    assert jobs[0].due == 50
    assert jobs[0].deadline == 60
    assert jobs[0].weight == 2.0

    assert len(jobs[0].operations) == 2
    assert jobs[0].operations[0].id == "OP-01"
    assert jobs[0].operations[1].id == "OP-02"

    assert jobs[1].id == "J-02"
    assert jobs[1].release is None
    assert len(jobs[1].operations) == 1

def test_reject_operation_with_unknown_job():
    job_rows = [
        {"job_id": "J-01"}
    ]

    operation_rows = [
        {"job_id": "J-99", "operation_id": "OP-01"}
    ]

    with pytest.raises(ValueError, match="Unknown job_id"):
        assemble_jobs(job_rows, operation_rows)



from packages.ingestion.assembler import assemble_choices


# MACHINE CHOICE TESTS

def test_assemble_choices_for_operations():
    job_rows = [
        {"job_id": "J-01"}
    ]

    operation_rows = [
        {"job_id": "J-01", "operation_id": "OP-01"}
    ]

    machine_rows = [
        {"machine_code": "M-01"},
        {"machine_code": "M-02"}
    ]

    choice_rows = [
        {
            "job_id": "J-01",
            "operation_id": "OP-01",
            "eligible_machine": "M-01",
            "processing_time": "20"
        },
        {
            "job_id": "J-01",
            "operation_id": "OP-01",
            "eligible_machine": "M-02",
            "processing_time": "15"
        }
    ]

    jobs = assemble_jobs(job_rows, operation_rows)

    assemble_choices(jobs, machine_rows, choice_rows)

    choices = jobs[0].operations[0].choices

    assert len(choices) == 2
    assert choices[0].machine == "M-01"
    assert choices[0].duration == 20
    assert choices[1].machine == "M-02"
    assert choices[1].duration == 15

def test_reject_choice_with_unknown_machine():
    jobs = assemble_jobs(
        [{"job_id": "J-01"}],
        [{"job_id": "J-01", "operation_id": "OP-01"}]
    )

    machine_rows = [{"machine_code": "M-01"}]

    choice_rows = [
        {
            "job_id": "J-01",
            "operation_id": "OP-01",
            "eligible_machine": "M-99",
            "processing_time": "20"
        }
    ]

    with pytest.raises(ValueError, match="Unknown machine"):
        assemble_choices(jobs, machine_rows, choice_rows)

def test_reject_choice_with_unknown_operation():
    jobs = assemble_jobs(
        [{"job_id": "J-01"}],
        [{"job_id": "J-01", "operation_id": "OP-01"}]
    )

    machine_rows = [{"machine_code": "M-01"}]

    choice_rows = [
        {
            "job_id": "J-01",
            "operation_id": "OP-99",
            "eligible_machine": "M-01",
            "processing_time": "20"
        }
    ]

    with pytest.raises(ValueError, match="Unknown operation"):
        assemble_choices(jobs, machine_rows, choice_rows)