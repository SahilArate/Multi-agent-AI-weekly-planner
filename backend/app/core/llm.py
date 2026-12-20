from typing import Optional, TypeVar

from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from loguru import logger
from pydantic import BaseModel

from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)


def get_llm(temperature: Optional[float] = None) -> ChatGroq:
    """Create the chat model using the central settings."""
    settings = get_settings()
    return ChatGroq(
        model=settings.llm_model,
        temperature=settings.llm_temperature if temperature is None else temperature,
        api_key=settings.groq_api_key,
        max_tokens=settings.llm_max_tokens,
        reasoning_effort=settings.llm_reasoning_effort,
    )


async def run_structured(
    system: str,
    human: str,
    schema: type[T],
    variables: dict,
    temperature: Optional[float] = None,
) -> T:
    """
    Call the LLM and get back a validated Pydantic object.

    - The model is forced to follow `schema`, so no manual JSON parsing.
    - Failed calls are retried automatically.
    """
    settings = get_settings()
    prompt = ChatPromptTemplate.from_messages([("system", system), ("human", human)])
    llm = get_llm(temperature).with_structured_output(schema)
    chain = (prompt | llm).with_retry(stop_after_attempt=settings.llm_max_retries)

    result = await chain.ainvoke(variables)
    logger.debug("Structured LLM call finished: {}", schema.__name__)
    return result