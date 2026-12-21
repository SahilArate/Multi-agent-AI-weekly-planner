from typing import List

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from loguru import logger
from pydantic import BaseModel, Field

from app.core.llm import get_llm
from app.core.rate_limit import enforce_http_limit, get_chat_limiter
from app.core.security import get_current_user_id

router = APIRouter(prefix="/api", tags=["chat"])

MAX_HISTORY_MESSAGES = 20


class ChatMessage(BaseModel):
    role: str
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(max_length=100)
    plan_context: str = Field(default="", max_length=20000)


SYSTEM_PROMPT = """You are an AI weekly planner assistant.
The user has this weekly plan context:
{plan_context}

Help the user understand, modify, and optimize their weekly plan.
When they ask to move or change events, describe what the updated schedule would look like.
Be concise, friendly, and specific. Use bullet points for lists."""


def _to_langchain_messages(messages: List[ChatMessage]) -> List[BaseMessage]:
    converted: List[BaseMessage] = []
    for msg in messages[-MAX_HISTORY_MESSAGES:]:
        if msg.role == "user":
            converted.append(HumanMessage(content=msg.content))
        elif msg.role in ("assistant", "ai"):
            converted.append(AIMessage(content=msg.content))
    return converted


@router.post("/chat")
async def chat(request: ChatRequest, user_id: str = Depends(get_current_user_id)):
    enforce_http_limit(get_chat_limiter(), user_id)

    try:
        system = SYSTEM_PROMPT.format(
            plan_context=request.plan_context or "No plan loaded yet."
        )
        messages: List[BaseMessage] = [SystemMessage(content=system)]
        messages += _to_langchain_messages(request.messages)

        response = await get_llm(temperature=0.5).ainvoke(messages)
        return {"response": response.content}

    except Exception as e:
        logger.exception(f"Chat failed: {e}")
        raise HTTPException(status_code=500, detail="Chat failed. Please try again.")