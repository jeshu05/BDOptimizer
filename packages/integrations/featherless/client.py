
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables
PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

API_KEY = os.getenv("FEATHERLESS_API_KEY")
MODEL = os.getenv("FEATHERLESS_MODEL")

if not API_KEY or not MODEL:
    raise ValueError("Featherless configuration is missing!")

# Create the shared AI client
client = OpenAI(
    base_url="https://api.featherless.ai/v1",
    api_key=API_KEY
)

def generate_response(system_prompt, user_prompt, json_mode=False):

    request_options = {}

    if json_mode:
        request_options["response_format"] = {
            "type": "json_object"
        }

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.2,
        max_tokens=6000,
        **request_options
    )

    if not response.choices:
        raise RuntimeError("Featherless returned no response choices.")

    choice = response.choices[0]

    print("\n--- FEATHERLESS DEBUG ---")
    print("Finish reason:", choice.finish_reason)
    print("Usage:", response.usage.model_dump() if response.usage else "Unavailable")
    print("-------------------------\n")

    if choice.finish_reason == "length":
        raise RuntimeError(
            "AI response was truncated because it reached the output token limit."
        )

    content = choice.message.content

    if not content or not content.strip():
        raise RuntimeError("Featherless returned no visible text.")

    return content.strip()

if __name__ == "__main__":
    answer = generate_response(
        "You are BDOptimizer's AI assistant.",
        "Explain BDOptimizer in one sentence."
    )
    print("AI Response:", answer)