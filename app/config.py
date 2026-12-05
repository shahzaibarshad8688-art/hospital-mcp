from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All app settings, read from environment variables / .env file."""

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    DB_PATH: str = "hospital.db"

    OPENFDA_BASE_URL: str = "https://api.fda.gov"
    FHIR_BASE_URL: str = "https://hapi.fhir.org/baseR4"

    MCP_HOST: str = "127.0.0.1"
    MCP_PORT: int = 8000
    API_PORT: int = 9000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def mcp_url(self) -> str:
        return f"http://{self.MCP_HOST}:{self.MCP_PORT}/mcp"


settings = Settings()
