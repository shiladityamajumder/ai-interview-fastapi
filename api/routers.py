# api/routers.py
from fastapi import FastAPI
from core.config import settings

from api.v1 import auth

def register_routers(app: FastAPI):
    prefix = settings.API_V1_STR
    app.include_router(auth.router, prefix=f"{prefix}/auth", tags=["auth"])
