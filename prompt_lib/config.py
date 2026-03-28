import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    db_path: str = "./prompts.db"
    llm_provider: str = "offline"  # 'openai', 'gemini', or 'offline'
    openai_api_key: str = ""
    gemini_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "all-MiniLM-L6-v2"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    class Config:
        env_file = ".env"

settings = Settings()
