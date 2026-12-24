import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.utils.response import create_response

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get(
    "/",
    status_code=status.HTTP_200_OK,
    summary="Health check endpoint",
    description="200 when the API and its database answer, 503 otherwise",
)
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as exc:
        logger.error(
            "health check: database unreachable", exc_info=exc, extra={"event": "db_unreachable"}
        )
        return create_response(
            success=False,
            data={"status": "error", "database": "unavailable"},
            message="Database unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    data = {
        "status": "ok",
        "message": "Service is healthy",
        "database": "connected",
        "version": "0.1.0",
    }

    return create_response(data=data, message="Health check successful")
