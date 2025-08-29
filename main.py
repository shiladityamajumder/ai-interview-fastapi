# main.py

# =========================== #
#        Standard Imports     #
# =========================== #
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from datetime import datetime, timezone
import psutil
import socket
import httpx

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
#        Router Imports       #
# =========================== #
from fastapi import APIRouter, Request, status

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
@app.get(
    "/",
    tags=["Health"],
    summary="API Health Check",
    response_description="Returns health status and metadata",
    status_code=status.HTTP_200_OK,
    responses={
        200: {
            "description": "API health check successful",
            "content": {
                "application/json": {
                    "example": {
                        "status": "healthy",
                        "service": "AI Interview Platform",
                        "version": "1.0.0",
                        "environment": "development",
                        "timestamp": "2025-08-29T10:12:17.489125+00:00",
                        "host": "kubuntu",
                        "system": {
                            "cpu_percent": 28.1,
                            "memory_percent": 58.4
                        },
                        "client": {
                            "ip": "103.135.229.48",
                            "user_agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:142.0) Gecko/20100101 Firefox/142.0",
                            "location": {
                                "country": "United States",
                                "countryCode": "US",
                                "region": "California",
                                "city": "San Francisco",
                                "zip": "94105",
                                "lat": 37.7749,
                                "lon": -122.4194,
                                "timezone": "America/Los_Angeles",
                                "isp": "Cloudflare, Inc.",
                                "org": "Cloudflare WARP",
                                "as": "AS13335 Cloudflare, Inc."
                            }
                        },
                        "message": "AI Interview Platform API is running smoothly"
                    }
                }
            },
        },
    },
)
async def read_root(request: Request):
    """
    Performs a health check for the API.

    **Authentication Not Required**

    **Description:**
    This endpoint checks the API's health, providing system metrics (CPU, memory) and client metadata (IP, user agent, location). A standardized response is returned with health status and metadata. Errors are returned for external service failures (e.g., IP lookup).

    **Request:**
    - Method: `GET`
    - Content-Type: None (no request body required)

    **Response:**
    - On success: Returns a standardized response with health status, system metrics, client metadata, and a confirmation message.
    - On failure: Returns a standardized error response for server errors (500) if external services fail.
    """
    # Initialize response data
    now = datetime.now(timezone.utc)

    # Extract client IP (support proxies/load balancers)
    client_host = request.client.host if request.client else None
    forwarded_for = request.headers.get("x-forwarded-for")
    real_ip = forwarded_for.split(",")[0].strip() if forwarded_for else client_host

    # Extract user-agent
    user_agent = request.headers.get("user-agent", "unknown")

    # real_ip = '103.175.168.47'
    # Lookup IP location (skip if localhost)
    location_details = {}
    if real_ip and real_ip != "127.0.0.1":
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"http://ip-api.com/json/{real_ip}")
                data = resp.json()
                if data.get("status") == "success":
                    location_details = {
                        "country": data.get("country"),
                        "countryCode": data.get("countryCode"),
                        "region": data.get("regionName"),
                        "city": data.get("city"),
                        "zip": data.get("zip"),
                        "lat": data.get("lat"),
                        "lon": data.get("lon"),
                        "timezone": data.get("timezone"),
                        "isp": data.get("isp"),
                        "org": data.get("org"),
                        "as": data.get("as"),
                    }
        except Exception as e:
            location_details = {"error": str(e)}

    # Build response
    response = {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
        "timestamp": now.isoformat(),
        "host": socket.gethostname(),
        "system": {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_percent": psutil.virtual_memory().percent,
        },
        "client": {
            "ip": real_ip,
            "user_agent": user_agent,
            "location": location_details,
        },
        "message": f"{settings.PROJECT_NAME} API is running smoothly"
    }

    logger.info(
        "Health check accessed",
        extra={"status": response["status"], "client_ip": real_ip}
    )
    return response

# =========================== #
#          App Entry          #
# =========================== #
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=settings.PORT, reload=settings.RELOAD)