import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.router.router import api_router
from app.core.config import settings
from app.core.database import Base, engine
from app.core.database import SessionLocal
from app.ai.rag.chroma_store import migrate_legacy_embeddings
#--------------------------------------------------
# Import all models here to ensure they are registered with SQLAlchemy
from app.models.usersModel import User
from app.models.plantModel import Plant
from app.models.chatModel import ChatSession
from app.models.chatMessageModel import ChatMessage
from app.models.sensor_readingsModel import SensorReading
from app.models.documentModel import Document, DocumentChunk
from app.models.disease_detectionModel import DiseaseDetection
#--------------------------------------------------
# 2. Trigger table creation in PostgreSQL
Base.metadata.create_all(bind=engine)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    db = SessionLocal()
    try:
        migrated_count = migrate_legacy_embeddings(db)
        if migrated_count:
            logger.info("Migrated %s document embeddings to ChromaDB.", migrated_count)
    finally:
        db.close()

    serial_reader = None
    if settings.IOT_SERIAL_PORT:
        if settings.IOT_DEVICE_PLANT_ID is None:
            raise RuntimeError(
                "IOT_DEVICE_PLANT_ID must be set when IOT_SERIAL_PORT is configured"
            )
        from app.iot.serial_ingest import SerialSensorReader

        serial_reader = SerialSensorReader(
            port=settings.IOT_SERIAL_PORT,
            baud_rate=settings.IOT_SERIAL_BAUD,
            plant_id=settings.IOT_DEVICE_PLANT_ID,
        )
        serial_reader.start()

    try:
        yield
    finally:
        if serial_reader is not None:
            serial_reader.stop()


# --------------------------------------------------
# Application
# --------------------------------------------------

app = FastAPI(
    title="AgriAI API",
    description="Intelligent agricultural assistant and smart farm management API",
    version="0.1.0",
    lifespan=lifespan,
)

# --------------------------------------------------
# CORS
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")
# --------------------------------------------------
# API Routes
# --------------------------------------------------

app.include_router(
    api_router,
    prefix="/api",
)


# --------------------------------------------------
# Health Check
# --------------------------------------------------

@app.get("/")
async def root():
    return {
        "name": "AgriAI API",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
    }