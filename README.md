# BDOptimizer

BDOptimizer is an AI-powered Business Decision and Optimization system covering **scheduling**, **allocation**, **inventory**, and **routing**. AI agents translate natural-language business requests and multi-table operational datasets into validated optimization schemas, coordinate with a mathematical optimization engine, and explain verified engine outputs.

## What Is Implemented

- **Agents (`packages/agents/`)**:
  - **Analyst Agent** (`analyst/agent.py`, `analyst/models.py`): Classifies domain (`retail`, `logistics`, `manufacturing`), problem type (`allocation`, `inventory`, `routing`, `scheduling`), objective, and missing/ambiguous information (`BusinessAnalysis`), and interprets verified optimizer outputs (`interpret_optimization_result` -> `ResultInterpretation`).
  - **Requirements Agent** (`requirements/agent.py`, `requirements/models.py`): Organizes required datasets, metadata, objectives, and constraint categories (`organize_requirements` -> `OrganizedRequirements`) and validates structured engine payloads (`check_requirements` -> `RequirementsResult`).
  - **Extraction Agent** (`extraction/agent.py`, `extraction/models.py`): Extracts supported hard/soft business rules (`RuleExtractionResult`) while keeping unsupported rules separate.
  - **Mapping Agent** (`mapping/agent.py`, `mapping/models.py`): Maps unfamiliar CSV column names to supported engine target fields with confidence scores, confirmation flags, and unsupported-column handling.
- **Multi-CSV Ingestion & Schema Mapping (`packages/ingestion/`)**:
  - `csv_reader.py`: Validates and reads CSV files with UTF-8 BOM support.
  - `models.py`: Pydantic input schema for scheduling (`SchedulingInput`, `Machine`, `Outage`, `Job`, `Operation`, `MachineChoice`, `FrozenAssignment`).
  - `assembler.py`: Validates and assembles scheduling tables (`machines`, `outages`, `jobs`, `operations`, `choices`, `frozen`) plus planning `horizon` and `objective` metadata into `SchedulingInput`. Rejects unsupported columns rather than silently dropping data.
  - `mapper.py`: Connects `read_csv` and `map_business_columns` across multiple CSV files and translates mapped columns for scheduling assembly.
- **Planning Coordinator (`packages/planning/`)**:
  - `coordinator.py`, `models.py`: Orchestrates `Analyst -> Requirements -> Extraction -> Mapping & Ingestion -> Validation -> OptimizationEngine -> Diagnostics -> Result Interpretation`.
- **Optimization Contracts & Diagnostics (`packages/optimization/`)**:
  - `validation/contracts.py`: `OptimizationRequest`, `OptimizationResponse`, `ConstraintViolation`, `validate_optimization_request`.
  - `solvers/interface.py`: `OptimizationEngine` protocol and `UnimplementedOptimizationEngine` placeholder.
  - `diagnostics/diagnostics.py`: Deterministic `diagnose_optimization_result` computing scheduling KPIs and verifying horizon, eligibility, duration, release, deadline, outage, machine non-overlap, and frozen assignment constraints.

## Required Scheduling CSV Files & Columns

| CSV File | Required? | Expected Columns |
|---|---|---|
| `machines.csv` | Required | `machine_code` |
| `outages.csv` | Optional | `machine_code`, `downtime_start`, `downtime_end` |
| `jobs.csv` | Required | `job_id`, `release_time` (opt), `due_date` (opt), `deadline` (opt), `job_priority` (opt), `return_duration` (opt) |
| `operations.csv` | Required | `job_id`, `operation_id` |
| `choices.csv` | Required | `job_id`, `operation_id`, `eligible_machine`, `processing_time` |
| `frozen.csv` | Optional | `job_id`, `operation_id`, `machine_code`, `frozen_start`, `frozen_end` |

Custom business column names are supported through `packages/ingestion/mapper.py` via the Mapping Agent.

## Setup & Running Tests

1. Copy `.env.example` to `.env` and configure `FEATHERLESS_API_KEY` and `FEATHERLESS_MODEL` for live LLM calls.
2. Install dependencies (`openai`, `pydantic`, `python-dotenv`, `pytest`).
3. Run the test suite:

```powershell
python -m pytest -v
```

## Connecting Member 1's Optimization Engine

Implement a solver class matching `packages.optimization.solvers.interface.OptimizationEngine`:

```python
from packages.optimization.validation.contracts import (
    OptimizationRequest,
    OptimizationResponse,
)

class Member1Solver:
    def solve(self, request: OptimizationRequest) -> OptimizationResponse:
        payload = request.as_engine_dict()
        # Run mathematical optimization on `payload` and `request.extracted_rules`
        return OptimizationResponse(
            problem_type=request.problem_type,
            status="optimal",
            objective_name=request.objective,
            objective_value=...,
            solution={"makespan": ..., "assignments": [...]},
        )
```

Pass `engine=Member1Solver()` to `coordinate_optimization_workflow(...)` in `packages/planning/coordinator.py`.

## Current Incomplete Components

- Mathematical solvers in `packages/optimization/` (`solvers/`, `compiler/`, `constraints/`, `objectives/`, `baselines/`) are placeholders pending Member 1's engine implementation.
- Multi-CSV assemblers and Pydantic input models for `allocation`, `inventory`, and `routing` are not yet implemented; those problem types currently require pre-structured `available_data` dictionaries matching `REQUIRED_FIELDS` in `packages/agents/requirements/agent.py`.
- Application entrypoints under `apps/` (`api/`, `web/`, `worker/`) are still scaffold placeholders.
