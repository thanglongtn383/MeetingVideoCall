from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "MeetHub"
    database_url: str = "mssql+pyodbc://sa:YourStrong!Passw0rd@localhost:1433/MeetingDB?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
    db_pool_size: int = 20
    db_max_overflow: int = 40
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720
    livekit_url: str = "ws://localhost:7880"
    livekit_api_url: str = "http://localhost:7880"
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "devsecret"
    recordings_path: str = "./recordings"
    allow_self_register: bool = True
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
    ]


settings = Settings()
