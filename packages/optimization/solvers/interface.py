from typing import Protocol

from packages.optimization.validation.contracts import (
    OptimizationRequest,
    OptimizationResponse,
)


class OptimizationEngine(Protocol):
    """
    Port interface for Member 1's mathematical optimization engine.

    Any concrete solver (OR-Tools, Pyomo, HiGHS, etc.) must implement `solve`
    accepting an `OptimizationRequest` and returning an `OptimizationResponse`.
    """

    def solve(self, request: OptimizationRequest) -> OptimizationResponse:
        ...


class UnimplementedOptimizationEngine:
    """
    Explicit placeholder adapter used while `packages/optimization/solvers/`
    has no mathematical solver implementation.

    This adapter never fabricates solutions or calls an LLM to solve the
    optimization problem; it returns status="not_implemented".
    """

    def solve(self, request: OptimizationRequest) -> OptimizationResponse:
        return OptimizationResponse(
            problem_type=request.problem_type,
            status="not_implemented",
            objective_name=request.objective,
            objective_value=None,
            solution=None,
            error_message=(
                f"Optimization solver for problem_type='{request.problem_type}' "
                "is not yet implemented in packages/optimization/solvers/. "
                "Request has been validated and packaged, but no optimization "
                "was executed."
            ),
            solver_metadata={
                "engine_implemented": False,
                "expected_interface": "packages.optimization.solvers.interface.OptimizationEngine.solve",
            },
        )
