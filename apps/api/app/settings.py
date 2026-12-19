from pydantic import SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "app"
    # What the browser can reach: presigned POST target and image URLs. The api itself
    # talks to s3_endpoint_url, which is a compose-internal hostname.
    s3_public_url: str = "http://localhost:9000"
    s3_region: str = "us-east-1"

    # No defaults: a missing secret must stop the process, not fall back to a known value.
    jwt_access_secret: SecretStr
    jwt_refresh_secret: SecretStr
    csrf_secret: SecretStr

    access_ttl_seconds: int = 15 * 60
    refresh_ttl_seconds: int = 14 * 24 * 60 * 60
    refresh_grace_seconds: int = 30
    cookie_secure: bool = True
    allowed_origins: list[str] = ["http://localhost:3000"]


settings = Settings()  # type: ignore[call-arg]  # secrets come from the environment
