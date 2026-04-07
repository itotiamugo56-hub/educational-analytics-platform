# api_gateway/routers/v1/__init__.py
from fastapi import APIRouter
from . import health, students, classes, teachers, ingestion, processing, analytics

router = APIRouter(prefix="/v1")
router.include_router(health.router)
router.include_router(students.router)
router.include_router(classes.router)
router.include_router(teachers.router)
router.include_router(ingestion.router)
router.include_router(processing.router)
router.include_router(analytics.router)