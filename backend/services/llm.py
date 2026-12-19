import json
import os
import re
import httpx

def generate(prompt):
    provider = os.getenv("LLM_PROVIDER", "gemini")
    if provider == "langchain":
        from langchain_google_genai import ChatGoogleGenerativeAI
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("Set GEMINI_API_KEY in .env.")
        model = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL","gemini-3.8-flash"),
                                       google_api_key=key, temperature=0.2, max_retries=2)
        result = model.invoke(prompt)
        raw = result.content
        if isinstance(raw,list):
            raw = "".join(part.get("text","") for part in raw if isinstance(part,dict) and part.get("type")=="text")
    elif provider == "ollama":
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
        raise RuntimeError("LLM_PROVIDER must be langchain, gemini or ollama.")
    if not raw:
        raise ValueError("Model returned no text.")
    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip(), flags=re.I)
    return json.loads(raw)
