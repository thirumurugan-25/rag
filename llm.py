import os

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = "gemini-3.5-flash-lite"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def generate(prompt):
    if not API_KEY:
        raise RuntimeError("GEMINI_API_KEY not found. Check your .env file.")
    response = requests.post(
        URL,
        headers={"x-goog-api-key": API_KEY},
        json={"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
        timeout=60,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Gemini error {response.status_code}: {response.text[:300]}")
    return response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


if __name__ == "__main__":
    print(generate("In one sentence, what is machine learning?"))