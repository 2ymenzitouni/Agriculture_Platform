import secrets
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.api.router.dependencies import get_current_user, get_db
from app.core.config import settings
from app.models.usersModel import User
from app.schemas.sensor_readingsSchema import SensorReadingCreate, SensorReadingResponse
from app.services.sensor_readingsService import SensorReadingService

router = APIRouter(prefix="/sensor-readings", tags=["Sensor Readings"])


@router.post("/", response_model=SensorReadingResponse, status_code=status.HTTP_201_CREATED)
def create_sensor_reading(
    reading_in: SensorReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Record new sensor metrics for a specific plant.
    """
    service = SensorReadingService(db)
    return service.create_reading(reading_in, current_user.id)


@router.post(
    "/iot",
    response_model=SensorReadingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_iot_sensor_reading(
    reading_in: SensorReadingCreate,
    db: Session = Depends(get_db),
    x_device_api_key: str | None = Header(default=None),
):
    if not settings.IOT_DEVICE_API_KEY or not settings.IOT_DEVICE_PLANT_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="IoT ingestion is not fully configured",
        )
    if x_device_api_key is None or not secrets.compare_digest(
        x_device_api_key,
        settings.IOT_DEVICE_API_KEY,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device API key",
        )
    if reading_in.plant_id != settings.IOT_DEVICE_PLANT_ID:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Device is not authorized for this plant",
        )

    service = SensorReadingService(db)
    return service.create_device_reading(reading_in)


@router.get("/plant/{plant_id}", response_model=List[SensorReadingResponse])
def get_plant_sensor_readings(
    plant_id: UUID,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retrieve historical sensor readings for a given plant.
    """
    service = SensorReadingService(db)
    return service.get_readings_by_plant(
        plant_id,
        current_user.id,
        skip=skip,
        limit=limit,
    )