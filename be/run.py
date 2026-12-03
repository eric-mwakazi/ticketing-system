import uvicorn

from app.config import settings
from app.logging_config import setup_logging

"""
Run script for the Ticketing System application.
"""
if __name__ == "__main__":
    setup_logging()
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
        log_config=None,
    )
