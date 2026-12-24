from fastapi import FastAPI

from app.middlewares.clientid import setup_clientid_middleware
from app.middlewares.cors import setup_cors_middleware
from app.middlewares.logging import setup_logging_middleware


def setup_middlewares(app: FastAPI) -> None:
    """
    Set up all middlewares for the application.

    Args:
        app: FastAPI application instance
    """
    # Set up CORS middleware
    setup_cors_middleware(app)

    # Set up client ID middleware
    setup_clientid_middleware(app)

    # Added last so it is outermost and logs every response, including client ID rejections
    setup_logging_middleware(app)
