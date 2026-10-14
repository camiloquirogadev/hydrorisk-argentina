"""Configuración del backend."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip() or None
MODEL_VERSION = os.getenv("MODEL_VERSION", "v0.1")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://127.0.0.1:5173")
