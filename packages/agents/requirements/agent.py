
from packages.agents.requirements.models import RequirementsResult


# Required top-level fields for Member 1's engine
REQUIRED_FIELDS = {
    "allocation": ["currency", "supplies", "demands", "lanes"],
    "inventory": ["currency", "storage_capacity", "items"],
    "routing": ["vehicles", "stops", "travel_minutes"],
    "scheduling": ["horizon", "machines", "jobs"]
}


# Required fields inside each record
NESTED_SCHEMAS = {
    "allocation": {
        "supplies": ["id", "product", "units"],
        "demands": ["id", "product", "units"],
        "lanes": ["id", "source", "demand", "unit_cost_minor"]
    },

    "inventory": {
        "items": {
            "fields": ["id", "initial", "lead_periods"],
            "children": {
                "periods": [
                    "demand",
                    "max_order",
                    "unit_cost_minor"
                ]
            }
        }
    },

    "routing": {
        "vehicles": ["id", "capacity", "return_by"],
        "stops": ["id", "units", "latest"]
    },

    "scheduling": {
        "machines": ["id"],
        "jobs": {
            "fields": ["id", "due", "operations"],
            "children": {
                "operations": {
                    "fields": ["id", "choices"],
                    "children": {
                        "choices": ["machine", "duration"]
                    }
                }
            }
        }
    }
}


def validate_records(records, path, schema, missing, invalid):

    if not isinstance(records, list):
        invalid.append(f"{path} must be a list.")
        return

    if not records:
        invalid.append(f"{path} cannot be empty.")
        return

    # Support simple and nested schemas
    if isinstance(schema, list):
        required = schema
        children = {}
    else:
        required = schema["fields"]
        children = schema.get("children", {})

    for index, record in enumerate(records):

        record_path = f"{path}[{index}]"

        if not isinstance(record, dict):
            invalid.append(f"{record_path} must be an object.")
            continue

        # Check required fields
        for field in required:
            if field not in record or record[field] is None:
                missing.append(f"{record_path}.{field}")

        # Check nested records
        for child_name, child_schema in children.items():

            if child_name not in record or record[child_name] is None:
                missing.append(f"{record_path}.{child_name}")
                continue

            validate_records(
                record[child_name],
                f"{record_path}.{child_name}",
                child_schema,
                missing,
                invalid
            )


def check_requirements(problem_type: str, available_data: dict):

    if problem_type not in REQUIRED_FIELDS:
        raise ValueError(
            f"Unsupported problem type: {problem_type}"
        )

    if not isinstance(available_data, dict):
        raise ValueError("Available data must be a dictionary.")

    missing_fields = []
    invalid_fields = []

    # Check top-level scalar fields
    nested_fields = NESTED_SCHEMAS[problem_type]

    for field in REQUIRED_FIELDS[problem_type]:

        if field in nested_fields:
            continue

        if field not in available_data or available_data[field] is None:
            missing_fields.append(field)

    # Check nested records
    for field, schema in nested_fields.items():

        if field not in available_data or available_data[field] is None:
            missing_fields.append(field)
            continue

        validate_records(
            available_data[field],
            field,
            schema,
            missing_fields,
            invalid_fields
        )

    # Check routing travel matrix
    if problem_type == "routing":
        matrix = available_data.get("travel_minutes")
        stops = available_data.get("stops")

        if matrix is not None and isinstance(stops, list):

            expected_size = len(stops) + 1

            if not isinstance(matrix, list) or len(matrix) != expected_size:
                invalid_fields.append(
                    f"travel_minutes must contain {expected_size} rows."
                )
            else:
                for index, row in enumerate(matrix):

                    if not isinstance(row, list) or len(row) != expected_size:
                        invalid_fields.append(
                            f"travel_minutes row {index} has an invalid size."
                        )
                        continue

                    for value in row:
                        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                            invalid_fields.append(
                                f"travel_minutes row {index} contains an invalid value."
                            )
                            break

    # Generate clarification questions
    questions = [
        f"Please provide the missing information: {field}."
        for field in missing_fields
    ]

    questions.extend(
        f"Please correct: {field}"
        for field in invalid_fields
    )

    if invalid_fields:
        status = "invalid_data"
    elif missing_fields:
        status = "needs_information"
    else:
        status = "ready_for_formulation"

    return RequirementsResult(
        problem_type=problem_type,
        is_complete=not missing_fields and not invalid_fields,
        missing_fields=missing_fields,
        invalid_fields=invalid_fields,
        clarification_questions=questions,
        status=status
    )


# Test the Requirements Agent
if __name__ == "__main__":

    sample_data = {
        "currency": "INR",
        "storage_capacity": 1000,

        "items": [
            {
                "id": "PRODUCT-001",
                "initial": 200,
                "lead_periods": 1,

                "periods": [
                    {
                        "demand": 100,
                        "receipts": 0,
                        "max_order": 500,
                        "unit_cost_minor": 1000,
                        "setup_cost_minor": 5000,
                        "holding_cost_minor": 20,
                        "safety_stock": 50
                    },
                    {
                        "demand": 300,
                        "receipts": 0,
                        "max_order": 500,
                        "unit_cost_minor": 1200,
                        "holding_cost_minor": 20,
                        "safety_stock": 50
                    }
                ]
            }
        ]
    }

    result = check_requirements(
        problem_type="inventory",
        available_data=sample_data
    )

    print("\nBDOptimizer - Requirements Analysis")
    print(result.model_dump_json(indent=2))
