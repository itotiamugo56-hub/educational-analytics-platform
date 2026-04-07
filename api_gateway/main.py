"""FastAPI app factory with all middleware."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from .config.settings import get_settings
from .middleware.auth_middleware import AuthMiddleware
from .middleware.rate_limit_middleware import RateLimitMiddleware
from .middleware.trace_middleware import TraceMiddleware
from .core.exceptions.handlers import register_exception_handlers
from .routers.v1 import students, classes, ingestion, health, teachers, processing, analytics, alerts

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    app.state.settings = settings
    yield
    # Shutdown - cleanup if needed


def create_app() -> FastAPI:
    """Application factory."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        lifespan=lifespan,
    )
    
    # Register exception handlers FIRST (before middleware)
    register_exception_handlers(app)
    
    # CORS - Allow all origins for development
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000", "http://localhost:8000", "*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )
    
    # Trusted hosts
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.allowed_hosts,
    )
    
    # Custom middleware (order matters - executes bottom-up)
    app.add_middleware(RateLimitMiddleware)           # Rate limiting
    app.add_middleware(AuthMiddleware)                # Auth before rate limit
    app.add_middleware(TraceMiddleware)               # First - injects trace ID
    
    # Routers
    app.include_router(students.router)
    app.include_router(classes.router)
    app.include_router(ingestion.router)
    app.include_router(health.router)
    app.include_router(teachers.router)
    app.include_router(processing.router)
    app.include_router(analytics.router)
    app.include_router(alerts.router)
    
    return app


# Create the app instance for uvicorn
app = create_app()