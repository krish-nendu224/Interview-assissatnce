from dotenv import load_dotenv
load_dotenv()

import os
from google import genai

api_key = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

models_to_try = [
    "gemini-2.0-flash",
    "gemini-2.0-flash-001",
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-2.0-flash-lite",
]

for name in models_to_try:
    try:
        response = client.models.generate_content(
            model=name,
            contents="Say hello in one word."
        )
        print(f"WORKS: {name} -> {response.text}")
    except Exception as e:
        print(f"FAILED: {name} -> {str(e)[:100]}")