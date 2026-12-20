from typing import List, Literal

from loguru import logger
from pydantic import BaseModel, Field

from app.core.llm import run_structured


class ParsedGoal(BaseModel):
    title: str = Field(description="Short name for the goal")
    hours_per_week: float = Field(ge=0, description="Realistic hours needed per week")
    priority: Literal["high", "medium", "low"]
    preferred_time: Literal["morning", "afternoon", "evening", "any"]
    category: Literal["study", "health", "work", "personal"]


class GoalAgentOutput(BaseModel):
    goals: List[ParsedGoal]
    summary: str = Field(description="One sentence summary of all goals")


SYSTEM_PROMPT = """You are the Goal Agent in a multi-agent weekly planning system.

Read the user's weekly goals and convert each one into a structured goal.
Estimate realistic weekly hours. Daily goals multiply by the number of days.
Keep titles short."""


async def run_goal_agent(user_input: str) -> GoalAgentOutput:
    logger.info("Goal Agent started")

    result = await run_structured(
        system=SYSTEM_PROMPT,
        human="{user_input}",
        schema=GoalAgentOutput,
        variables={"user_input": user_input},
    )

    logger.success("Goal Agent done: {} goals", len(result.goals))
    return result