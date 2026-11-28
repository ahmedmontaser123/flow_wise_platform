
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_PORT: int = 5432
    POSTGRES_HOST: str = "localhost"

    PGADMIN_DEFAULT_EMAIL: str
    PGADMIN_DEFAULT_PASSWORD: str
    PGADMIN_PORT: int = 5050

    CHUNK_SIZE: int = 512000

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    ALLOW_ADMIN_REGISTRATION: bool = True
    MAX_CV_UPLOAD_SIZE_BYTES: int = 10485760
    CV_STORAGE_PATH: Path = Path("../data_storage/cv_files")

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        extra="ignore"
    )


def get_settings():
    return Settings()
