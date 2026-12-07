
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve .env relative to the src directory
SRC_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = SRC_DIR / ".env"


class Settings(BaseSettings):
    # PostgreSQL
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_PORT: int = 5432
    POSTGRES_HOST: str = "localhost"

    # pgAdmin
    PGADMIN_DEFAULT_EMAIL: str
    PGADMIN_DEFAULT_PASSWORD: str
    PGADMIN_PORT: int = 5050

    # CV Processing
    CHUNK_SIZE: int = 512000
    MAX_CV_UPLOAD_SIZE_BYTES: int = 10485760
    CV_STORAGE_PATH: Path = Path("../data_storage/cv_files")

    # HR Authentication (JWT)
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    ALLOW_ADMIN_REGISTRATION: bool = True

    # Groq
    GROQ_API_KEY: str | None = None
    GROQ_API_URL: str | None = None

    # Cohere
    COHERE_API_KEY: str | None = None
    COHERE_API_URL: str | None = None

    # Hugging Face
    HUGGINGFACE_MODEL_NAME: str | None = None
    HUGGINGFACE_BASE_MODEL_NAME: str | None = None

    # Generation Configuration
    GENERATION_BACKEND: str | None = None
    GENERATION_BACKEND_GROQ: str | None = None
    INPUT_MAX_CHARACTER: int | None = None
    MAX_OUTPUT_TOKENS: int | None = None
    TEMPERATURE: float | None = None

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        extra="ignore",
    )


def get_settings() -> Settings:
    return Settings()
