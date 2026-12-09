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
