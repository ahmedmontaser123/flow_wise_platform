from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from services.skills_catalog_service import SkillsCatalog


skills_router = APIRouter(prefix="/api/skills", tags=["Skills"])


def get_skills_catalog(request: Request) -> SkillsCatalog:
    catalog = getattr(request.app.state, "skills_catalog", None)
    if catalog is None:
        raise RuntimeError("Skills catalog was not initialized during application startup.")
    return catalog


@skills_router.get("/search", response_model=list[str])
def search_skills(
    q: Annotated[str, Query(max_length=120)] = "",
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
    catalog: SkillsCatalog = Depends(get_skills_catalog),
) -> list[str]:
    return catalog.search(q, limit)
