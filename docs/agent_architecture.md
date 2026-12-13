# BDOptimizer Agent & Optimization Integration Architecture

## 1. End-to-End Execution Flow

`coordinate_optimization_workflow` in `packages/planning/coordinator.py` connects the agents, ingestion pipeline, optimization engine contract, deterministic diagnostics, and business-level result interpretation:

```text
User Request (+ optional CSV files & metadata)
    │
    ▼
Analyst Agent (`packages/agents/analyst/agent.py`)
    │  -> `BusinessAnalysis` (domain, problem_type, decision_type, objective, ambiguities)
    ▼
Requirements Agent (`packages/agents/requirements/agent.py`)
    │  -> `OrganizedRequirements` (required datasets, metadata, constraint categories)
    ▼
Extraction Agent (`packages/agents/extraction/agent.py`)
    │  -> `RuleExtractionResult` (`RuleProposal` list, unsupported_rules, clarification_questions)
    ▼
Mapping Agent + Multi-CSV Ingestion (`packages/agents/mapping/agent.py` + `packages/ingestion/mapper.py`)
    │  -> `MappedCSVBundle` -> `SchedulingInput` (via `packages/ingestion/assembler.py`)
    ▼
Validation (`packages/optimization/validation/contracts.py`)
    │  -> `OptimizationRequest` validated against `check_requirements`
    ▼
Optimization Engine (`packages/optimization/solvers/interface.py`)
    │  -> `OptimizationEngine.solve(OptimizationRequest) -> OptimizationResponse`
    │     (Current default: `UnimplementedOptimizationEngine` returning `status="not_implemented"`)
    ▼
Diagnostics (`packages/optimization/diagnostics/diagnostics.py`)
    │  -> `DiagnosticReport` (deterministic feasibility, KPI, and constraint checks)
    ▼
Result Interpretation (`packages/agents/analyst/agent.py::interpret_optimization_result`)
    │  -> `ResultInterpretation` (grounded strictly in `DiagnosticReport` & `OptimizationResponse`)
```

## 2. Scheduling Multi-CSV Ingestion

`packages/ingestion/assembler.py` assembles six scheduling CSV tables into `SchedulingInput` (`packages/ingestion/models.py`):

| File | Required Columns | Optional Columns |
|---|---|---|
| `machines.csv` | `machine_code` | — |
| `outages.csv` (optional) | `machine_code`, `downtime_start`, `downtime_end` | — |
| `jobs.csv` | `job_id` | `release_time`, `due_date`, `deadline`, `job_priority`, `return_duration` |
| `operations.csv` | `job_id`, `operation_id` | — |
| `choices.csv` | `job_id`, `operation_id`, `eligible_machine`, `processing_time` | — |
| `frozen.csv` (optional) | `job_id`, `operation_id`, `machine_code`, `frozen_start`, `frozen_end` | — |

### Design & Compatibility Notes

- **Unsupported Columns**: Unexpected columns (such as `capacity` in `machines.csv`) are explicitly rejected by `assembler.py` and flagged as `unsupported` by `packages/ingestion/mapper.py` rather than being silently discarded.
- **`FrozenAssignment.operation` Identifier Convention**: `FrozenAssignment` (`packages/ingestion/models.py`) defines `operation: str` without a separate `job_id` field, while `Operation.id` is scoped per `Job`. `assemble_frozen` validates `(job_id, operation_id)` against assembled jobs and encodes `FrozenAssignment.operation` as `f"{job_id}:{operation_id}"` to preserve job identity without altering `models.py`.

## 3. Optimization Engine Interface Status

The mathematical solver directories under `packages/optimization/` (`baselines/`, `compiler/`, `constraints/`, `objectives/`, `solvers/`) currently contain no solver implementation from Member 1.

- **Contract**: `OptimizationRequest` and `OptimizationResponse` in `packages/optimization/validation/contracts.py`.
- **Port**: `OptimizationEngine` protocol in `packages/optimization/solvers/interface.py`.
- **Placeholder**: `UnimplementedOptimizationEngine` returns `status="not_implemented"` with `solution=None`. No LLM or mock heuristic ever fabricates optimization solutions.
- **Integration**: Pass any `OptimizationEngine` implementation into `coordinate_optimization_workflow(..., engine=your_solver)`. For `scheduling`, `request.input_data` is a validated `SchedulingInput` (or `request.as_engine_dict()`). For `allocation`, `inventory`, and `routing`, `coordinate_optimization_workflow` currently accepts pre-structured `available_data` dicts matching `REQUIRED_FIELDS` / `NESTED_SCHEMAS` in `packages/agents/requirements/agent.py`.

## 4. Non-Scheduling Status (`allocation`, `inventory`, `routing`)

- **Supported today**: Business analysis (`Analyst`), requirements organization and schema validation (`Requirements`), rule extraction (`Extraction`), CSV column mapping (`Mapping`), optimization request packaging, and workflow orchestration (`coordinate_optimization_workflow(..., available_data=...)`).
- **Not yet implemented**: Multi-CSV assemblers and Pydantic input models (equivalent to `SchedulingInput` and `packages/ingestion/assembler.py`) for `allocation`, `inventory`, and `routing`. Passing raw `csv_files` without `available_data` for those three problem types returns `status="validation_failed"` with an explicit message rather than silently forwarding un-assembled tables.
