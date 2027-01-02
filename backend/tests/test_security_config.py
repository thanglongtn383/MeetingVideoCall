import pytest

from app import ratelimit
from app.config import Settings, enforce_secrets, secret_problems
from app.database import SessionLocal

STRONG = "k3Jd9sLq2VmX8pRt5WzA1bNc7YhUe4Fg"


def make_settings(**overrides) -> Settings:
    values = {
        "jwt_secret": STRONG,
        "livekit_api_key": "meethub-prod",
        "livekit_api_secret": STRONG,
        "app_env": "production",
    }
    values.update(overrides)
    return Settings(**values)


def test_strong_secrets_pass_in_production():
    cfg = make_settings()

    assert secret_problems(cfg) == []
    assert enforce_secrets(cfg) == []


def test_default_jwt_secret_is_refused_in_production():
    cfg = make_settings(jwt_secret="change-me")

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        enforce_secrets(cfg)


def test_default_livekit_secret_is_refused_in_production():
    cfg = make_settings(livekit_api_secret="devsecret", livekit_api_key="devkey")

    with pytest.raises(RuntimeError) as excinfo:
        enforce_secrets(cfg)
    assert "LIVEKIT_API_SECRET" in str(excinfo.value)
    assert "LIVEKIT_API_KEY" in str(excinfo.value)


def test_placeholder_from_env_example_is_refused():
    cfg = make_settings(jwt_secret="replace-with-a-long-random-secret-value-here")

    with pytest.raises(RuntimeError):
        enforce_secrets(cfg)


def test_short_secret_is_refused_in_production():
    cfg = make_settings(jwt_secret="too-short")

    problems = secret_problems(cfg)

    assert any("ít nhất" in p for p in problems)


def test_weak_secrets_only_warn_in_development():
    cfg = make_settings(app_env="development", jwt_secret="change-me", livekit_api_secret="devsecret")

    problems = enforce_secrets(cfg)

    assert len(problems) >= 2


def test_login_failures_are_counted_in_the_database():
    key = "nguoi-thu-nghiem"
    with SessionLocal() as db:
        for _ in range(3):
            ratelimit.record_failure(db, key)
        assert ratelimit.retry_after(db, key, max_failures=5, window_seconds=600) is None
        ratelimit.record_failure(db, key)
        ratelimit.record_failure(db, key)
        wait = ratelimit.retry_after(db, key, max_failures=5, window_seconds=600)
        assert wait is not None and 0 < wait <= 600
        ratelimit.reset(db, key)
        assert ratelimit.retry_after(db, key, max_failures=5, window_seconds=600) is None


def test_failure_counts_survive_a_new_session():
    key = "khoi-dong-lai"
    with SessionLocal() as db:
        for _ in range(2):
            ratelimit.record_failure(db, key)
    with SessionLocal() as db:
        assert ratelimit.retry_after(db, key, max_failures=2, window_seconds=600) is not None
