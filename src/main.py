
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from models.db.connection_database import engine
from routes import *
from services.skills_catalog_service import SkillsCatalog

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.skills_catalog = SkillsCatalog.from_xlsx()
    try:
        yield
    finally:
        del app.state.skills_catalog


app = FastAPI(lifespan=lifespan)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(hr_auth_router)
app.include_router(hr_admin_router)
app.include_router(hr_member_router)
app.include_router(candidate_apply_router)
app.include_router(cv_router)
app.include_router(candidate_router)
app.include_router(job_router)
app.include_router(skills_router)
