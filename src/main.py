
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from helpers import get_settings
from stores.LLM import LLMProviderFactory
from routes import *
from routes import cv_router
from services.skills_catalog_service import SkillsCatalog

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Initialize application state
    app.generation_client = None
        
    app.state.skills_catalog = None

    # Initialize Skills Catalog
    try:
        app.state.skills_catalog = SkillsCatalog.from_xlsx()
    except Exception:
        logger.exception("Skills catalog could not be loaded")

    # Initialize LLM Generation Client
    settings = get_settings()
    

    try:
        llm_provider_factory = LLMProviderFactory(settings)

        generation_client = llm_provider_factory.create(
            provider=settings.GENERATION_BACKEND
        )
        
        if generation_client is None:
            logger.error(
                "Unknown generation backend: %s",
                settings.GENERATION_BACKEND
            )
        else:
            generation_client.set_generation_model(
                settings.HUGGINGFACE_MODEL_NAME
            )
            app.generation_client = generation_client
        

    except Exception:
        logger.exception("Generation model could not be loaded")

    logger.info("Application started")

    try:
        yield
    finally:
        app.generation_client = None
        app.generation_client_scoring = None
        app.state.skills_catalog = None
        logger.info("Application shutdown")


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
