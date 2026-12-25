from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, NaiveDatetime

from app.config import Settings, get_settings
from app.demo import SAMPLE_REQUEST, saved_plan
from app.household import DEMO_HELPERS, Helper
from app.plan import Plan, make_plan
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.store import TaskNotFound
from app.task import TaskError
from app.tasks_api import router as tasks_router
from app.verdict import Verdict, judge_reply
from app.when import now_ist

app = FastAPI(title="GharSet API")
app.include_router(tasks_router)

SarvamDep = Annotated[Sarvam, Depends(get_sarvam)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
# Short limits: these requests cost credits.
ShortText = Annotated[str, Field(min_length=1, max_length=400)]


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
    }


@app.post("/api/plan")
async def create_plan(body: PlanRequest, sarvam: SarvamDep, settings: SettingsDep) -> Plan:
    try:
        return await make_plan(sarvam, body.text, DEMO_HELPERS, now_ist())
    except SarvamError:
        if not settings.demo_mode or body.text.strip() != SAMPLE_REQUEST:
            raise
        return saved_plan(now_ist())


@app.get("/api/helpers")
def list_helpers() -> list[Helper]:
    return DEMO_HELPERS


@app.post("/api/verdict")
async def create_verdict(body: VerdictRequest, sarvam: SarvamDep) -> Verdict:
    return await judge_reply(sarvam, body.question, body.reply, body.planned_for, now_ist().date())
