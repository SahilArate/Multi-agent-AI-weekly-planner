from typing import List, Literal

from loguru import logger
from pydantic import BaseModel, Field

from app.core.llm import run_structured


class EnergySlot(BaseModel):
    time_of_day: Literal["morning", "afternoon", "evening"]
    energy_level: Literal["high", "medium", "low"]
    best_for: str = Field(description="Kind of work that suits this time, for example deep work")


class EnergyAgentOutput(BaseModel):
    energy_profile: List[EnergySlot]
    peak_hours: str = Field(description="Best hours of the day, for example 6am-12pm")
    low_hours: str = Field(description="Lowest energy hours, for example 2pm-4pm")
    summary: str


SYSTEM_PROMPT = """You are the Energy Agent in a multi-agent weekly planning system.

Analyze the user's energy patterns and decide the best times for different kinds of tasks.
Create one energy profile entry for each part of the day:
- morning (6am-12pm)
- afternoon (12pm-6pm)
- evening (6pm-11pm)

If the user gives no clear preference, assume a typical person: high energy in the morning,
a dip after lunch, medium energy in the evening."""


async def run_energy_agent(user_preferences: str) -> EnergyAgentOutput:
    logger.info("Energy Agent started")

    result = await run_structured(
        system=SYSTEM_PROMPT,
        human="My preferences and habits: {preferences}",
        schema=EnergyAgentOutput,
        variables={"preferences": user_preferences},
    )

    logger.success("Energy Agent done")
    return result