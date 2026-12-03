import uvicorn

from app.config import settings
from app.logging_config import setup_logging

if __name__ == "__main__":
    setup_logging()
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
        log_config=None,  # use the standard logging setup above
    )
