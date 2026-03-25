"""Application configuration loaded from environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Oura Ring OAuth2
    oura_client_id: str = ""
    oura_client_secret: str = ""
    oura_access_token: str = ""
    oura_refresh_token: str = ""

    # Garmin Connect
    garmin_email: str = ""
    garmin_password: str = ""

    # Function Health
    function_health_email: str = ""
    function_health_password: str = ""

    # RepCount
    repcount_csv_dir: Path = Path("data/repcount")

    # Database
    database_path: Path = Path("data/raz_fitness.db")

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path}"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


def get_settings() -> Settings:
    return Settings()
