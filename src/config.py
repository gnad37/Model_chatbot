"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Centralized configuration for retrieval, generation, verification, and paths."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Paths
    project_root: Path = PROJECT_ROOT
    corpus_dir: Path = PROJECT_ROOT / "data" / "corpus"
    benchmark_dir: Path = PROJECT_ROOT / "data" / "benchmark"
    survey_dir: Path = PROJECT_ROOT / "data" / "survey"
    index_dir: Path = PROJECT_ROOT / "data" / "index"
    logs_dir: Path = PROJECT_ROOT / "outputs" / "logs"
    reports_dir: Path = PROJECT_ROOT / "outputs" / "reports"
    charts_dir: Path = PROJECT_ROOT / "outputs" / "charts"
    survey_output_dir: Path = PROJECT_ROOT / "outputs" / "survey"
    frontend_dir: Path = PROJECT_ROOT / "frontend"

    # LLM settings
    llm_provider: str = "auto"  # auto | gemini | openai | groq | ollama | local_extractive
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    gemini_fallback_models: str = "gemini-3.1-flash-lite,gemini-3.5-flash-lite"
    gemini_rate_limit_delay: float = 0.4
    gemini_max_retries: int = 2
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    llm_timeout_seconds: float = 60.0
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
        """Create required data and output directories if missing."""
        for d in (
            self.corpus_dir,
            self.benchmark_dir,
            self.survey_dir,
            self.index_dir,
            self.logs_dir,
            self.reports_dir,
            self.charts_dir,
            self.survey_output_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
