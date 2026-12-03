from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def _parse_csv_list(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass
class Config:
    language: str = field(default_factory=lambda: os.getenv("ASSISTANT_LANGUAGE", "es"))
    whisper_model: str = field(default_factory=lambda: os.getenv("WHISPER_MODEL", "small"))
    whisper_device: str = field(default_factory=lambda: os.getenv("WHISPER_DEVICE", "auto"))
    whisper_compute_type: str = field(default_factory=lambda: os.getenv("WHISPER_COMPUTE_TYPE", "default"))
    llm_backend: str = field(default_factory=lambda: os.getenv("LLM_BACKEND", "local"))
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "Qwen/Qwen2.5-1.5B-Instruct"))
    hf_token: Optional[str] = field(
        default_factory=lambda: (os.getenv("HF_TOKEN").strip() if os.getenv("HF_TOKEN") and os.getenv("HF_TOKEN").strip() else None)
    )
    gemini_api_key: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("GEMINI_API_KEY").strip()
            if os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_API_KEY").strip()
            else None
        )
    )
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest"))
    max_new_tokens: int = field(default_factory=lambda: int(os.getenv("MAX_NEW_TOKENS", "300")))
    form_path: str = field(default_factory=lambda: os.getenv("FORM_PATH", "forms/catalogo_productos.json"))
    data_dir: str = field(default_factory=lambda: os.getenv("DATA_DIR", "data"))
    host: str = field(default_factory=lambda: os.getenv("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "7860")))
    storage_mirror: str = field(default_factory=lambda: os.getenv("STORAGE_MIRROR", "none").strip().lower() or "none")
    google_credentials_path: Optional[str] = field(
        default_factory=lambda: (
            os.getenv("GOOGLE_CREDENTIALS_PATH").strip()
            if os.getenv("GOOGLE_CREDENTIALS_PATH") and os.getenv("GOOGLE_CREDENTIALS_PATH").strip()
            else None
        )
    )
    sheet_id: Optional[str] = field(
        default_factory=lambda: (os.getenv("SHEET_ID").strip() if os.getenv("SHEET_ID") and os.getenv("SHEET_ID").strip() else None)
    )
    sheet_exclude_fields: list[str] = field(
        default_factory=lambda: _parse_csv_list(os.getenv("SHEET_EXCLUDE_FIELDS", "observaciones"))
    )
    sheet_daily_tabs: bool = field(
        default_factory=lambda: os.getenv("SHEET_DAILY_TABS", "false").strip().lower() in ("1", "true", "yes", "si", "sí")
    )
