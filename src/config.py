"""Application configuration loaded from environment variables and .env."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _vercel_tmp_sub(name: str, local_default: Path) -> Path:
    if os.environ.get("VERCEL"):
        return Path(tempfile.gettempdir()) / "model_knnn" / name
    return local_default


class Settings(BaseSettings):
    """Centralized configuration for retrieval, generation, verification, and paths."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Read-only bundled project paths
    project_root: Path = PROJECT_ROOT
    corpus_dir: Path = PROJECT_ROOT / "data" / "corpus"
    benchmark_dir: Path = PROJECT_ROOT / "data" / "benchmark"
    survey_dir: Path = PROJECT_ROOT / "data" / "survey"
    reports_dir: Path = PROJECT_ROOT / "outputs" / "reports"
    charts_dir: Path = PROJECT_ROOT / "outputs" / "charts"
    frontend_dir: Path = PROJECT_ROOT / "frontend"

    # Writable runtime paths (automatically routed to /tmp/model_knnn on Vercel)
    index_dir: Path = Field(default_factory=lambda: _vercel_tmp_sub("index", PROJECT_ROOT / "data" / "index"))
    logs_dir: Path = Field(default_factory=lambda: _vercel_tmp_sub("logs", PROJECT_ROOT / "outputs" / "logs"))
    survey_output_dir: Path = Field(default_factory=lambda: _vercel_tmp_sub("survey", PROJECT_ROOT / "outputs" / "survey"))
    upload_corpus_dir: Path = Field(default_factory=lambda: _vercel_tmp_sub("uploads", PROJECT_ROOT / "data" / "corpus"))
    runtime_reports_dir: Path = Field(default_factory=lambda: _vercel_tmp_sub("reports", PROJECT_ROOT / "outputs" / "reports"))
    runtime_charts_dir: Path = Field(default_factory=lambda: _vercel_tmp_sub("charts", PROJECT_ROOT / "outputs" / "charts"))

    # LLM settings
    llm_provider: str = "auto"  # auto | gemini | openai | groq | ollama | local_extractive
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_models: str = "gemini-2.5-flash,gemini-3.5-flash,gemini-3.1-flash-lite"
    gemini_rate_limit_delay: float = 0.0
    gemini_max_retries: int = 1
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    llm_timeout_seconds: float = 20.0
    llm_temperature: float = 0.1

    # Embedding & NLI backends
    embedding_backend: str = "auto"  # auto | gemini | huggingface | tfidf_svd
    embedding_model: str = "intfloat/multilingual-e5-small"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dim: int = 768
    nli_backend: str = "auto"  # auto | huggingface | heuristic
    nli_model: str = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
    allow_model_download: bool = False

    # Retrieval & Chunking parameters
    baseline_top_k: int = 4
    proposed_top_k: int = 6
    chunk_target_chars: int = 900
    chunk_overlap_chars: int = 120
    rrf_k: int = 60

    # Verification thresholds
    similarity_pass: float = 0.45
    similarity_warn: float = 0.25
    nli_entail_pass: float = 0.55
    nli_contra_err: float = 0.50
    numeric_tolerance: float = 0.01

    # --- Security / hardening ---------------------------------------------
    # Deployment stage. On "prod" the interactive API docs and the corpus
    # upload endpoint are disabled (see pentest M-05, M-07).
    env: str = "dev"  # dev | prod
    # Expose /docs, /redoc, /openapi.json. Forced off when env == "prod".
    expose_api_docs: bool = True
    # Allow runtime corpus ingestion. Forced off when env == "prod" so the
    # benchmark corpus used by Tabs 2/3/4 stays fixed and reproducible.
    allow_corpus_upload: bool = True
    # CORS allow-list (comma separated). "*" keeps the permissive default for
    # local dev; set explicit origins in production (pentest L-07).
    cors_allow_origins: str = "*"
    # Comma-separated HTTP-level rate limits per client IP, each "name:max:window_seconds".
    # Overridable via the RATE_LIMITS env var.
    rate_limits: str = (
        "compare:10:60,verify:20:60,experiment:3:3600,upload:5:3600,survey:30:60,default:60:60"
    )
    # Disable all rate limiting (e.g. for load tests). Keep False in production.
    disable_rate_limit: bool = False
    # Max uploaded file size in bytes for corpus / text extraction.
    max_upload_bytes: int = 5 * 1024 * 1024
    # Secret used to derive the hidden A/B survey assignment. MUST be set to a
    # stable value in production so blinding survives serverless restarts; a
    # weak built-in default is used otherwise (blinds casual inspection only).
    survey_blind_secret: str = ""
    # Salt for one-way IP hashing in survey audit records.
    ip_hash_salt: str = "model-chatbot-ip-salt"
    # Attach the proposed system's automated verification hints to survey
    # claims. This is the measured treatment; set False for a stricter blind.
    survey_reveal_verification_hints: bool = True
    # Reject survey submissions whose per-version review time is implausibly
    # short (bot / careless). 0 disables.
    survey_min_mttv_seconds: float = 5.0

    @property
    def is_prod(self) -> bool:
        return str(self.env).strip().lower() == "prod"

    @property
    def effective_blind_secret(self) -> str:
        return self.survey_blind_secret or "insecure-default-blind-secret-set-SURVEY_BLIND_SECRET"

    def parse_rate_limits(self) -> dict[str, tuple[int, float]]:
        """Parse `rate_limits` into {bucket: (max_requests, window_seconds)}."""
        out: dict[str, tuple[int, float]] = {}
        for item in str(self.rate_limits).split(","):
            item = item.strip()
            if not item:
                continue
            parts = item.split(":")
            if len(parts) != 3:
                continue
            name, mx, win = parts
            try:
                out[name.strip()] = (int(mx), float(win))
            except ValueError:
                continue
        out.setdefault("default", (60, 60.0))
        return out

    def ensure_directories(self) -> None:
        """Create writable runtime directories if missing (safe on read-only serverless hosts)."""
        for d in (
            self.index_dir,
            self.logs_dir,
            self.survey_output_dir,
            self.upload_corpus_dir,
            self.runtime_reports_dir,
            self.runtime_charts_dir,
        ):
            try:
                d.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
