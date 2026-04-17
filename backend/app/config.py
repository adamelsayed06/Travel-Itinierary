from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://travel:travel@db:5432/travel_itinerary"
    openai_api_key: str
    cors_origin: str = "http://localhost:5173"

    class Config:
        env_file = ".env"


settings = Settings()
