from typing import List

from loguru import logger
from pydantic import BaseModel, Field

from app.core.llm import run_structured


class DayBalance(BaseModel):
    day: str
    work_hours: float = Field(ge=0)
    health_hours: float = Field(ge=0)
    study_hours: float = Field(ge=0)
    personal_hours: float = Field(ge=0)
    is_balanced: bool


class BalanceAgentOutput(BaseModel):
    daily_balance: List[DayBalance]
    warnings: List[str]
    recommendations: List[str]
    summary: str


SYSTEM_PROMPT = """You are the Balance Agent in a multi-agent weekly planning system.

Make sure the weekly plan keeps a healthy balance across all life areas.
Check that no single day is overloaded and every category gets appropriate time.

Rules:
- No more than 10 hours of work and study combined per day
- At least 1 hour of health or exercise per week
- At least 1 rest day or light day per week
- Add a warning for any day with more than 12 hours of scheduled tasks

Cover all 7 days, Monday to Sunday, in daily_balance."""


async def run_balance_agent(goals_json: str, free_slots_json: str) -> BalanceAgentOutput:
    logger.info("Balance Agent started")

    result = await run_structured(
        system=SYSTEM_PROMPT,
        human="Goals: {goals}\n\nAvailable slots: {slots}",
        schema=BalanceAgentOutput,
        variables={"goals": goals_json, "slots": free_slots_json},
    )

    logger.success("Balance Agent done")
    return result