"""Gemini structured inference; validate every response against local contracts."""
import os
import re
import httpx


class ProviderHTTPError(Exception):
    def __init__(self, response):
        self.status_code = response.status_code
        self.response = response
        super().__init__(f"Gemini HTTP {self.status_code}")


# REST generateContent accepts a subset of JSON Schema. Local Pydantic
# validation continues to enforce the full schema, including string lengths
# and custom dependency-graph validation.
_SUPPORTED_KEYS = {
    "$id", "$defs", "$ref", "$anchor", "type", "format", "title",
    "description", "enum", "items", "prefixItems", "minItems", "maxItems",
    "minimum", "maximum", "anyOf", "oneOf", "properties",
    "additionalProperties", "required", "propertyOrdering",
}


def _response_schema(node):
    if isinstance(node, list):
        return [_response_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    return {
        key: (
            {name: _response_schema(value) for name, value in item.items()}
            if key in {"$defs", "properties"} and isinstance(item, dict)
            else _response_schema(item)
        )
        for key, item in node.items()
        if key in _SUPPORTED_KEYS
    }


async def generate_json(schema, payload, instruction):
    model = os.environ["GEMINI_MODEL"].strip().removeprefix("models/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", model):
        raise ValueError("Invalid Gemini model ID")
    config = {
        "responseMimeType": "application/json",
        "responseJsonSchema": _response_schema(schema.model_json_schema()),
        "temperature": 0.2,
        "maxOutputTokens": 4096,
    }
    # 2.5 Flash's thinking budget can be disabled. It is optional for these
    # compact typed tasks; do not send this parameter to unrelated models.
    if re.match(r"^gemini-2\.5-flash(?:-lite)?(?:-|$)", model):
        config["thinkingConfig"] = {"thinkingBudget": 0}
    body = {
        "systemInstruction": {"parts": [{"text": instruction}]},
        "contents": [{"role": "user", "parts": [{"text": payload}]}],
        "generationConfig": config,
    }
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(18, connect=5), follow_redirects=False
        ) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()},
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
