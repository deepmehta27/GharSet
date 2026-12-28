import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import DataError, OperationalError
from pydantic import BaseModel, Field, NaiveDatetime

from app.config import Settings, get_settings
from app.demo import saved_plans
from app.household import Helper, Home
from app.limits import LimitReached, Limits, get_limits
from app.listener import language_of
from app.phone import get_home
from app.photo import router as photo_router
from app.plan import Plans, make_plans
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.store import TaskNotFound, open_store
from app.task import TaskError
from app.tasks_api import Following
from app.tasks_api import router as tasks_router
from app.text import Text
from app.verdict import Verdict, judge_reply
from app.voice_api import router as voice_router
from app.when import now_ist

log = logging.getLogger("gharset")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.check_real_calls()
    settings.check_public_site()
    async with open_store(settings.database_url.get_secret_value()) as store:
        app.state.store = store
        app.state.following = Following()
        yield
        # Before the database closes, because they still write there.
        await app.state.following.stop()


app = FastAPI(title="GharSet API", lifespan=lifespan)
app.include_router(tasks_router)
app.include_router(voice_router)
app.include_router(photo_router)

SarvamDep = Annotated[Sarvam, Depends(get_sarvam)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
LimitsDep = Annotated[Limits, Depends(get_limits)]
HomeDep = Annotated[Home, Depends(get_home)]
# Short limits: these requests cost credits.
ShortText = Annotated[Text, Field(min_length=1, max_length=400)]


class PlanRequest(BaseModel):
    text: ShortText


class VerdictRequest(BaseModel):
    question: ShortText
    reply: ShortText
    # Indian time, for example 2026-12-26T18:00. A time with another timezone is refused.
    planned_for: NaiveDatetime


@app.exception_handler(SarvamError)
async def sarvam_error(request: Request, error: SarvamError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"error": str(error)})


@app.exception_handler(LimitReached)
async def limit_reached(request: Request, error: LimitReached) -> JSONResponse:
    return JSONResponse(status_code=429, content={"error": str(error)})


@app.exception_handler(OperationalError)
async def database_error(request: Request, error: OperationalError) -> JSONResponse:
    # The details can name the database server, so they stay in the log.
    log.error("Database problem: %s", type(error).__name__)
    message = "I can't reach my notes right now. Please try again in a moment."
    return JSONResponse(status_code=503, content={"error": message})


@app.exception_handler(RequestValidationError)
@app.exception_handler(DataError)
async def bad_data(request: Request, error: Exception) -> JSONResponse:
    # Something that isn't in the right form, or that the database can't look up. FastAPI's own
    # answer repeats what was sent, and fails if that can't be written back.
    message = "Something in there doesn't look right."
    return JSONResponse(status_code=422, content={"error": message})


@app.exception_handler(TaskError)
async def task_error(request: Request, error: TaskError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"error": str(error)})


@app.exception_handler(TaskNotFound)
async def task_not_found(request: Request, error: TaskNotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": "I can't find that task."})


@app.get("/health")
def health(settings: SettingsDep) -> dict[str, object]:
    return {
        "status": "ok",
        "demo_mode": settings.demo_mode,
        "sarvam_key_set": bool(settings.sarvam_api_key.get_secret_value()),
        "database_set": bool(settings.database_url.get_secret_value()),
    }


@app.post("/api/plans")
async def create_plans(
    body: PlanRequest, sarvam: SarvamDep, settings: SettingsDep, limits: LimitsDep, home: HomeDep
) -> Plans:
    try:
        await limits.one_live_request()
        plans = await make_plans(sarvam, body.text, home.helpers, now_ist())
    except SarvamError:
        plans = saved_plans(body.text, now_ist()) if settings.demo_mode else None
        if plans is None:
            raise
    plans.language = language_of(body.text)
    return plans


@app.get("/api/helpers")
def list_helpers(home: HomeDep) -> list[Helper]:
    return home.helpers


@app.post("/api/verdict")
async def create_verdict(body: VerdictRequest, sarvam: SarvamDep, limits: LimitsDep) -> Verdict:
    await limits.one_live_request()
    return await judge_reply(sarvam, body.question, body.reply, body.planned_for, now_ist().date())
