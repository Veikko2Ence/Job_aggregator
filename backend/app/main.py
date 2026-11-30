import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health, vacancies

app = FastAPI(title="JobAgg")

origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health.router, prefix="/api")
app.include_router(vacancies.router, prefix="/api")
