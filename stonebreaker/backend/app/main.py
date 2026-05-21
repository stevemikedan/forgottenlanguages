from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.database import engine
from app.routers import posts, variants, dictionary, tokens, stones, ai


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup: verify DB connection
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print("STONEBREAKER: Database connection verified")
    except Exception as e:
        print(f"STONEBREAKER: Database connection failed: {e}")
        print("STONEBREAKER: Application will start but database operations will fail")

    # Startup: initialize LLM service (non-blocking on failure)
    try:
        from app.services.llm_service import llm_service
        await llm_service.initialize()
        status = llm_service.get_status()
        enabled = [p for p, s in status["providers"].items() if s["enabled"]]
        print(f"STONEBREAKER: LLM service initialized (providers: {enabled or 'none'})")
    except Exception as e:
        print(f"STONEBREAKER: LLM service init failed (non-fatal): {e}")

    yield

    # Shutdown: dispose of engine
    await engine.dispose()
    print("STONEBREAKER: Database engine disposed")


app = FastAPI(
    title="STONEBREAKER",
    description=(
        "Backend API for decoding constructed languages from the Forgotten Languages blog. "
        "Provides post ingestion, dictionary management, token analysis, and Rosetta Stone matching."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware - allow all origins for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(posts.router, prefix="/api")
app.include_router(variants.router, prefix="/api")
app.include_router(dictionary.router, prefix="/api")
app.include_router(tokens.router, prefix="/api")
app.include_router(stones.router, prefix="/api")
app.include_router(ai.router, prefix="/api")


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    db_status = "unknown"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    llm_status = "unknown"
    try:
        from app.services.llm_service import llm_service
        llm_info = llm_service.get_status()
        llm_status = {
            "initialized": llm_info["initialized"],
            "providers_enabled": [
                p for p, s in llm_info["providers"].items() if s["enabled"]
            ],
        }
    except Exception:
        llm_status = "not initialized"

    return {
        "status": "ok",
        "service": "stonebreaker",
        "version": "0.1.0",
        "database": db_status,
        "llm_service": llm_status,
    }
