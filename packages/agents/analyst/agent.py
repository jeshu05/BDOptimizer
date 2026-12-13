
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from packages.integrations.featherless.client import generate_response

# Structure of the Business Analyst's response
class BusinessAnalysis(BaseModel):

    business_domain: Literal[
        "retail",
        "logistics",
        "manufacturing",
        "unknown"
    ]

    problem_type: Literal[
        "allocation",
        "inventory",
        "routing",
        "scheduling",
        "unknown"
    ]

    decision_type: str

    summary: str

    required_data: list[str] = Field(
        default_factory=list
    )

    clarification_questions: list[str] = Field(
        default_factory=list
    )

    @field_validator("business_domain", "problem_type", mode="before")
    @classmethod
    def normalize_values(cls, value):
        if not isinstance(value, str):
            return value

        value = value.strip().lower()

        aliases = {
            "resource allocation": "allocation",
            "stock allocation": "allocation",
            "inventory replenishment": "inventory",
            "vehicle routing": "routing",
            "vehicle assignment": "routing",
            "production scheduling": "scheduling"
        }

        return aliases.get(value, value)

# Instructions given to the AI
SYSTEM_PROMPT = """
You are the Business Analyst Agent of BDOptimizer.

BDOptimizer is a general-purpose business decision
optimization platform.

Its MVP supports three business domains:

1. Retail
2. Logistics
3. Manufacturing

The optimization engine supports exactly four problem types:

1. allocation
   Resource allocation, stock transfers and distribution.

2. inventory
   Inventory replenishment and procurement.

3. routing
   Vehicle routing and delivery planning.

4. scheduling
   Production and resource scheduling.

IMPORTANT DOMAIN MAPPING:

Retail:
- Stock transfer between stores -> allocation
- Distribution of products -> allocation
- Inventory replenishment -> inventory
- Procurement planning -> inventory

Logistics:
- Vehicle routing and delivery planning -> routing
- Delivery resource allocation without route planning -> allocation

Manufacturing:
- Production scheduling -> scheduling
- Machine and resource scheduling -> scheduling

Your job is to understand the user's business request.

Identify:

- Business domain.
- Optimization problem type.
- Decision type.
- Short explanation of the request.
- Business data required by the optimization engine.
- Missing information that needs clarification.

Do not invent business information.
Do not invent missing values.
Do not generate mathematical solver code.
Do not solve the optimization problem yourself.
Do not create unsupported problem types.

Use only these exact values:

business_domain:
retail, logistics, manufacturing, unknown

problem_type:
allocation, inventory, routing, scheduling, unknown

If the request is unclear, use unknown
and ask a clarification question.

Keep your response concise.
Use a maximum of 6 required data items.
Use a maximum of 3 clarification questions.

Return only complete, valid JSON.
Do not include markdown formatting.

Use exactly these JSON fields:

{
    "business_domain": "",
    "problem_type": "",
    "decision_type": "",
    "summary": "",
    "required_data": [],
    "clarification_questions": []
}
"""

def analyze_business_request(user_request: str):

    if not user_request.strip():
        raise ValueError("Business request cannot be empty.")

    response = generate_response(
        SYSTEM_PROMPT,
        user_request
    )

    result = BusinessAnalysis.model_validate_json(response)

    return result

# Test the agent
if __name__ == "__main__":

    request = (
        "Assign urgent deliveries first. "
        "Use only refrigerated vehicles for refrigerated goods. "
        "Do not exceed vehicle capacity. "
        "Minimize total delivery travel time."
    )

    result = analyze_business_request(request)

    print("\nBDOptimizer - Business Analysis")
    print(result.model_dump_json(indent=2))