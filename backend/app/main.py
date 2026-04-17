from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base
from app.api import collections

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Travel Itinerary API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.cors_origin],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(collections.router, prefix="/api")

@app.get("/")
def root():
    return {"status": "ok"}
