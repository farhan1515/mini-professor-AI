from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    openai_api_key: str
    database_url: str
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    upload_dir: str = "./uploads"
    secret_key: str = Field(min_length=16)  # JWT signing key; empty or short would allow forged tokens
    elevenlabs_api_key: str = ""
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""
    frontend_url: str = "http://localhost:3000"

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        # Handle all postgres URL formats
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://") and "+asyncpg" not in url:
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        # asyncpg doesn't understand sslmode — we handle SSL via connect_args
        # asyncpg rejects libpq query params (sslmode, channel_binding); SSL is set in connect_args
        return url.split("?", 1)[0]

    class Config:
        env_file = ".env"

settings = Settings()