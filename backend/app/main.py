from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.communities import router as communities_router
from app.api.health import router as health_router
from app.api.invites import router as invites_router
from app.api.profiles import router as profiles_router
from app.api.users import router as users_router
from app.core.config import get_settings
from app.core.errors import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)

settings = get_settings()

app = FastAPI(title="Hubble API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(NotFoundError)
def not_found_handler(_request, exc: NotFoundError):
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(PermissionDeniedError)
def permission_denied_handler(_request, exc: PermissionDeniedError):
    return JSONResponse(status_code=403, content={"detail": exc.message})


@app.exception_handler(ConflictError)
def conflict_handler(_request, exc: ConflictError):
    return JSONResponse(status_code=409, content={"detail": exc.message})


@app.exception_handler(BadRequestError)
def bad_request_handler(_request, exc: BadRequestError):
    return JSONResponse(status_code=400, content={"detail": exc.message})


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)
app.include_router(communities_router)
app.include_router(invites_router)
