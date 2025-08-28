# main.py

# =========================== #
#        Standard Imports     #
# =========================== #
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

# =========================== #
#       Internal Imports      #
# =========================== #
from core.config import settings
from core.logging import get_logger
from core.middleware import add_middlewares
from core.events import register_events
from core.exceptions import (
    APIException,
    api_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
    http_exception_handler,
)
from api.routers import register_routers

# =========================== #
#           Logger            #
# =========================== #
logger = get_logger("main")

# =========================== #
#         FastAPI App         #
# =========================== #
app = FastAPI(
    title=settings.PROJECT_NAME,
    debug=settings.DEBUG,
    version="1.0.0",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

# =========================== #
#     Exception Handlers      #
# =========================== #
app.add_exception_handler(APIException, api_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)

# =========================== #
#     Middleware & Events     #
# =========================== #
add_middlewares(app)
register_events(app)

# =========================== #
#         API Routers         #
# =========================== #
register_routers(app)

# =========================== #
#       Health Check Route    #
# =========================== #
@app.get("/", tags=["Health"])
async def read_root():
    """
    Root health check endpoint.
    """
    logger.info("Root endpoint accessed.")
    return {
        "message": f"Welcome to {settings.PROJECT_NAME} API",
        "version": "1.0.0"
    }

# =========================== #
#          App Entry          #
# =========================== #
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=settings.PORT, reload=settings.RELOAD)