"""Run the public web service with an optional mailbox subprocess."""
import os
import subprocess
import sys
import uvicorn

def main():
    child = None
    if os.getenv("TINY_MAILBOX_ENABLED") == "1":
        if not (os.getenv("TINY_MAILBOX_SEED") or os.getenv("AGENT_SEED")):
            raise RuntimeError("Set a stable mailbox seed before enabling the mailbox")
        env = dict(os.environ, TINY_MAILBOX_SENDERS="", PYTHONUNBUFFERED="1")
        child = subprocess.Popen([sys.executable, "-m", "backend.mailbox"], env=env)
    try:
        uvicorn.run("backend.public:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
    finally:
        if child is not None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()

if __name__ == "__main__":
    main()
