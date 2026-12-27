import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
model = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing from .env")

client = Groq(api_key=api_key)

response = client.chat.completions.create(
    model=model,
    messages=[
        {
            "role": "system",
            "content": "You are a helpful Class 12 educational assistant."
        },
        {
            "role": "user",
            "content": "Explain Newton's first law in simple words."
        }
    ],
)

print("\nMODEL:", model)
print("\nRESPONSE:")
print(response.choices[0].message.content)