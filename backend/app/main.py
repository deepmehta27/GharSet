from typing import Annotated

from fastapi import Depends, FastAPI

from app.config import Settings, get_settings

app = FastAPI(title="GharSet API")


@app.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, object]:
    return {
        "status": "ok",
        "demo_mode": settings.demo_mode,
        "sarvam_key_set": bool(settings.sarvam_api_key.get_secret_value()),
    }
