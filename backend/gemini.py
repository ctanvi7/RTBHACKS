"""Gemini structured inference; all output is validated against the existing contracts."""
import os
import re
import httpx

class ProviderHTTPError(Exception):
    def __init__(self, response):
        self.status_code = response.status_code
        self.response = response
        super().__init__(f"Gemini HTTP {self.status_code}")

async def generate_json(schema, payload, instruction):
    model = os.environ["GEMINI_MODEL"].removeprefix("models/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", model):
        raise ValueError("Invalid Gemini model ID")
    body = {
        "systemInstruction": {"parts": [{"text": instruction}]},
        "contents": [{"role": "user", "parts": [{"text": payload}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema.model_json_schema(),
            "temperature": 0.2,
            "maxOutputTokens": 4096,
        },
    }
    try:
        async with httpx.AsyncClient(timeout=40, follow_redirects=False) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                json=body,
            )
    except httpx.TimeoutException:
        raise TimeoutError("Gemini timeout") from None
    except httpx.RequestError:
        raise ConnectionError("Gemini connection failed") from None
    if response.is_error:
        raise ProviderHTTPError(response)
    data = response.json()
    candidates = data.get("candidates") or []
    if not candidates or candidates[0].get("finishReason") != "STOP":
        raise ValueError("Gemini did not complete structured output")
    parts = candidates[0].get("content", {}).get("parts", [])
    raw = "".join(part.get("text", "") for part in parts if not part.get("thought"))
    return schema.model_validate_json(raw)
