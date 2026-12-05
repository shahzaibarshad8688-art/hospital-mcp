from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All app settings, read from environment variables / .env file."""

    # ---- Hospital ----
    HOSPITAL_NAME: str = "City Hospital"
    PATIENT_ID_PREFIX: str = "MH-"

    # ---- AI (optional: the patient system works without it) ----
    AI_ENABLED: bool = True
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # ---- Database / backups ----
    DB_PATH: str = "hospital.db"
    SEED_DEMO_DATA: bool = False  # True = add 7 sample patients to an empty DB
    BACKUP_DIR: str = "backups"
    BACKUP_KEEP: int = 30  # how many daily backups to keep

    # ---- Login ----
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = ""  # used only to create the first admin account
    SECRET_KEY: str = ""  # signs login cookies; set a long random value
    SESSION_HOURS: int = 12

    # ---- Public data sources ----
    OPENFDA_BASE_URL: str = "https://api.fda.gov"
    FHIR_BASE_URL: str = "https://hapi.fhir.org/baseR4"
    ENABLE_FHIR_DEMO: bool = False  # public FHIR *test* server, not real patients

    # ---- Network ----
    # 127.0.0.1 = only this computer. 0.0.0.0 = other hospital computers on the LAN too.
    APP_HOST: str = "127.0.0.1"
    API_PORT: int = 9000
    MCP_HOST: str = "127.0.0.1"
    MCP_PORT: int = 8000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def mcp_url(self) -> str:
        return f"http://{self.MCP_HOST}:{self.MCP_PORT}/mcp"


settings = Settings()
