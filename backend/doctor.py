"""Safe setup diagnostics and explicit billable provider smoke tests."""
import argparse
import asyncio
import json
import os
import importlib.util
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

def checks():
    present = lambda name: bool(os.getenv(name, "").strip())
    return {
        "python_3_12_or_newer": sys.version_info >= (3, 12),
        "frontend_built": Path("dist/index.html").is_file(),
        "gemini_configured": present("GEMINI_API_KEY") and present("GEMINI_MODEL"),
        "openai_configured": present("OPENAI_API_KEY") and present("OPENAI_MODEL"),
        "luxor_enabled": os.getenv("TINY_LUXOR_ENABLED") == "1",
        "luxor_key_configured": present("LUXOR_API_KEY"),
        "luxor_key_format_valid": os.getenv("LUXOR_API_KEY", "").startswith(("lx_", "tk_")),
        "luxor_sdk_installed": importlib.util.find_spec("luxor_ai") is not None,
        "mailbox_seed_configured": len(os.getenv("TINY_MAILBOX_SEED", "")) >= 32,
        "mailbox_senders_configured": bool(os.getenv("TINY_MAILBOX_SENDERS", "").strip()),
        "public_origin_configured": present("TINY_PUBLIC_ORIGIN"),
        "public_tokens_configured": present("TINY_COMPANY_TOKEN_HASHES"),
    }

async def probe(provider):
    if provider == "gemini":
        from backend.gemini import generate_json
        from backend.contracts import Advice
        if not checks()["gemini_configured"]:
            raise RuntimeError("Gemini configuration missing")
        await generate_json(Advice, "Suggest one fundraiser activity.", "Return a JSON object with a text field.")
    elif provider == "openai":
        from backend.team import generate
        from backend.contracts import Advice
        if not checks()["openai_configured"]:
            raise RuntimeError("OpenAI configuration missing")
        result = await generate("Olivia", 0, json.dumps({"brief": {"people": 200, "budget": 25000}, "instruction": "Return one scheduling suggestion."}))
        Advice.model_validate(result)
    elif provider == "luxor":
        from backend.workstation import verify
        current = checks()
        if not current["luxor_enabled"]:
            raise RuntimeError("Set TINY_LUXOR_ENABLED=1 before the live Luxor probe")
        if not current["luxor_key_configured"] or not current["luxor_key_format_valid"]:
            raise RuntimeError("Luxor Workspace API key missing or invalid")
        if not current["luxor_sdk_installed"]:
            raise RuntimeError("Install the pinned luxor-ai SDK")
        evidence = await verify(
            2,
            b'<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>ElfWorks sandbox smoke test</title></head><body><h1>ElfWorks sandbox smoke test</h1></body></html>',
            lambda *_: None,
            "ElfWorks sandbox smoke test",
        )
        if evidence["status"] != "passed":
            raise RuntimeError("Luxor probe status: " + evidence["status"])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", choices=["gemini", "openai", "luxor"])
    parser.add_argument("--allow-cost", action="store_true")
    args = parser.parse_args()
    load_dotenv(override=False)
    print(json.dumps(checks(), indent=2))
    if not args.probe:
        print("Configuration only; no live provider requests performed.")
        return 0
    if not args.allow_cost:
        parser.error("Live probes may incur charges; add --allow-cost explicitly.")
    try:
        asyncio.run(probe(args.probe))
    except Exception as exc:
        print("Provider probe failed:", type(exc).__name__, file=sys.stderr)
        return 1
    print(args.probe + ": live probe passed (not a full mission)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
