from typing import Literal

from pydantic import BaseModel, Field


ProblemType = Literal[
    "allocation",
    "inventory",
    "routing",
    "scheduling"
]


class RequirementsResult(BaseModel):

    problem_type: ProblemType

    is_complete: bool

    missing_fields: list[str] = Field(
        default_factory=list
    )

    invalid_fields: list[str] = Field(
        default_factory=list
    )

    clarification_questions: list[str] = Field(
        default_factory=list
    )

    status: Literal[
        "needs_information",
        "invalid_data",
        "ready_for_formulation"
    ]