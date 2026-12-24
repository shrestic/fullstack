from fastapi import FastAPI
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from starlette.responses import HTMLResponse


def setup_swagger_documentation(app: FastAPI, api_prefix: str) -> None:
    """
    Set up custom Swagger and ReDoc documentation endpoints.

    Args:
        app: FastAPI application
        api_prefix: API prefix for documentation endpoints
    """

    @app.get(f"{api_prefix}/docs", include_in_schema=False)
    async def custom_swagger_ui_html() -> HTMLResponse:
        """Custom Swagger UI endpoint"""
        return get_swagger_ui_html(
            openapi_url=f"{api_prefix}/openapi.json",
            title=f"{app.title} - Swagger UI",
            swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
            swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
            swagger_favicon_url="/favicon.ico",
        )

    @app.get(f"{api_prefix}/redoc", include_in_schema=False)
    async def custom_redoc_html() -> HTMLResponse:
        """Custom ReDoc endpoint"""
        return get_redoc_html(
            openapi_url=f"{api_prefix}/openapi.json",
            title=f"{app.title} - ReDoc",
            redoc_js_url="https://cdn.jsdelivr.net/npm/redoc@next/bundles/redoc.standalone.js",
            redoc_favicon_url="/favicon.ico",
        )
