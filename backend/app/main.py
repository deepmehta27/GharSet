from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, NaiveDatetime

from app.config import Settings, get_settings
from app.household import DEMO_HELPERS
from app.plan import Plan, make_plan
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.verdict import Verdict, judge_reply
from app.when import now_ist

app = FastAPI(title="GharSet API")

SarvamDep = Annotated[Sarvam, Depends(get_sarvam)]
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


@app.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, object]:
    return {
        "status": "ok",
        "demo_mode": settings.demo_mode,
        "sarvam_key_set": bool(settings.sarvam_api_key.get_secret_value()),
    }


@app.post("/api/plan")
async def create_plan(body: PlanRequest, sarvam: SarvamDep) -> Plan:
    return await make_plan(sarvam, body.text, DEMO_HELPERS, now_ist())


@app.post("/api/verdict")
async def create_verdict(body: VerdictRequest, sarvam: SarvamDep) -> Verdict:
    return await judge_reply(sarvam, body.question, body.reply, body.planned_for, now_ist().date())
