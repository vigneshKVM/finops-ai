import sys
import os

# Add src/ to the path so Python can find routes, models, middleware, db
sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.auth import router as auth_router
from routes.jobs import router as jobs_router
from routes.matches import router as matches_router
from routes.chat import router as chat_router

app = FastAPI(
    title="FinOps AI API",
    description="AI-powered finance operations assistant",
    version="0.1.0",
)

# CORS — defaults to localhost:5173 for local dev; in AWS, Terraform sets
# ALLOWED_ORIGINS to include the CloudFront URL (comma-separated).
allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route groups
app.include_router(auth_router)
app.include_router(jobs_router)
app.include_router(matches_router)
app.include_router(chat_router)


@app.get("/health")
def health():
    """Simple health check — confirms the API is running."""
    return {"status": "ok"}
