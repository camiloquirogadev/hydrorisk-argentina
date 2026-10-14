from fastapi import APIRouter

from .. import config
from ..db import db_ok
from ..schemas import Health

router = APIRouter(tags=["meta"])


@router.get("/health", response_model=Health)
def health():
    return Health(status="ok", database=db_ok(), model_version=config.MODEL_VERSION)
