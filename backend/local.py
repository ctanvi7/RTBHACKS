"""Serve one built frontend and its API under the same loopback origin."""

from fastapi.staticfiles import StaticFiles
from .main import app

app.mount("/", StaticFiles(directory="dist", html=True), name="office")
