# api/routers.py
from fastapi import FastAPI


from api.v1 import auth

def register_routers(app: FastAPI):
    app.include_router(auth.router)
