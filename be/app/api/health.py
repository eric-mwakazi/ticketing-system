from typing import Any

from fastapi import APIRouter, status

import app.api.utils as utils

router = APIRouter(tags=["health"])


"""
Health check endpoint for the Ticketing System.
"""


@router.get("/healthz")
def healthz() -> dict[str, Any]:
    return utils.resp(status.HTTP_200_OK, "success", "server up")
