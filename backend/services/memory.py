import os
from functools import lru_cache
from config import DOMAINS

def enabled():
    return os.getenv("HINDSIGHT_ENABLED", "true").lower() == "true"

def bank_id(domain):
    if domain not in DOMAINS:
        raise ValueError("Invalid legal domain")
    return f"{os.getenv('HINDSIGHT_WORKSPACE', 'local-demo')}-india-{domain}"

@lru_cache(maxsize=1)
def client():
    from hindsight_client import Hindsight
    url = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai")
    key = os.getenv("HINDSIGHT_API_KEY")
    if not key and url.startswith("https://api.hindsight.ai"):
        raise RuntimeError("Set HINDSIGHT_API_KEY in .env.")
    kwargs = {"base_url": url}
    if key:
        kwargs["api_key"] = key
    return Hindsight(**kwargs)

def recall(domain, query):
    if not enabled():
        return []
    result = client().recall(bank_id=bank_id(domain), query=query)
    return [m.text for m in result.results][:10]

def retain(domain, correction):
    if not enabled():
        raise RuntimeError("Hindsight disabled")
    return client().retain(bank_id=bank_id(domain), content=correction)

def reflect(domain, query):
    if not enabled():
        raise RuntimeError("Hindsight disabled")
    result = client().reflect(bank_id=bank_id(domain), query=query)
    return getattr(result, "text", str(result))
