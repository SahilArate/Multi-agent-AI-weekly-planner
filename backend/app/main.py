import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.memory import router as memory_router
from app.api.plan import router as plan_router
from app.api.profile import router as profile_router

load_dotenv()
logger.info("Groq API key configured: {}", bool(os.getenv("GROQ_API_KEY")))

app = FastAPI(
    title="AI Weekly Planner",
    description="Multi-agent weekly planning system",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://multi-agent-ai-weekly-planner.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(plan_router)
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(profile_router)
app.include_router(memory_router)


@app.get("/")
async def root():
    return {"status": "AI Planner backend is running"}


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "version": "1.0.0",
        "openai_configured": bool(os.getenv("GROQ_API_KEY")),
    }