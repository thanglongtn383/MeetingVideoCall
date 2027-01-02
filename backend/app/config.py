from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "MeetHub"
    app_env: str = "development"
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


INSECURE_VALUES = {"change-me", "devsecret", "devkey", "test-secret-key"}
PLACEHOLDER_PREFIX = "replace-with"
MIN_SECRET_LENGTH = 32


def _is_weak(value: str) -> bool:
    return value in INSECURE_VALUES or value.startswith(PLACEHOLDER_PREFIX)


def secret_problems(cfg: Settings) -> list[str]:
    problems: list[str] = []
    if _is_weak(cfg.jwt_secret):
        problems.append("JWT_SECRET đang dùng giá trị mặc định hoặc chưa được đổi")
    elif len(cfg.jwt_secret) < MIN_SECRET_LENGTH:
        problems.append(f"JWT_SECRET phải dài ít nhất {MIN_SECRET_LENGTH} ký tự")
    if _is_weak(cfg.livekit_api_key):
        problems.append("LIVEKIT_API_KEY đang dùng giá trị mặc định hoặc chưa được đổi")
    if _is_weak(cfg.livekit_api_secret):
        problems.append("LIVEKIT_API_SECRET đang dùng giá trị mặc định hoặc chưa được đổi")
    elif len(cfg.livekit_api_secret) < MIN_SECRET_LENGTH:
        problems.append(f"LIVEKIT_API_SECRET phải dài ít nhất {MIN_SECRET_LENGTH} ký tự")
    return problems


def enforce_secrets(cfg: Settings) -> list[str]:
    problems = secret_problems(cfg)
    if problems and cfg.app_env.lower() == "production":
        raise RuntimeError("Từ chối khởi động ở chế độ production: " + "; ".join(problems))
    return problems


settings = Settings()
