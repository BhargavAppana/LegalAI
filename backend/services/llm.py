import json
import os
import re
import httpx

def generate(prompt):
    provider = os.getenv("LLM_PROVIDER", "gemini")
    if provider == "ollama":
        response = httpx.post(os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/") + "/api/chat",
            json={"model": os.getenv("OLLAMA_MODEL", "qwen3:4b"), "stream": False,
                  "format": "json", "messages": [{"role":"user","content":prompt}]}, timeout=120)
        response.raise_for_status()
        raw = response.json()["message"]["content"]
    elif provider == "gemini":
        from google import genai
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("Set GEMINI_API_KEY in .env.")
        client = genai.Client(api_key=key)
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"), contents=prompt)
        raw = response.text
    else:
        raise RuntimeError("LLM_PROVIDER must be gemini or ollama.")
    if not raw:
        raise ValueError("Model returned no text.")
    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip(), flags=re.I)
    return json.loads(raw)
