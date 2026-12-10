"""Liveness endpoint, intentionally public and free of infrastructure checks."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def live() -> dict[str, str]:
    """Report only that the process is running."""

    return {"status": "ok"}
