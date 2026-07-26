import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env file into os.environ
load_dotenv()


class Settings(BaseSettings):
    PROJECT_NAME: str = "Princeton TX Zoning Map Agent"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # API Keys
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY")
    
    # LLM Settings
    GEMINI_MODEL: str = "gemini-3.5-flash-lite" 
    
    # Download Directory
    DOWNLOAD_DIR: Path = Path("./downloads")
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    def setup_environment(self) -> None:
        """Sync environment variables for external libraries."""
        if self.GEMINI_API_KEY and not os.getenv("GOOGLE_API_KEY"):
            os.environ["GOOGLE_API_KEY"] = self.GEMINI_API_KEY
        
        # Ensure download directory exists
        self.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.setup_environment()
