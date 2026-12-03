from typing import Any

from fastapi import APIRouter

import app.api.utils as utils

router = APIRouter()


"""
Health check endpoint for the Ticketing System.
"""
@router.get("/healthz")
def healthz() -> dict[str, Any]:
    return utils.resp(utils.SUCCESS_CODE, "success", "server up")
