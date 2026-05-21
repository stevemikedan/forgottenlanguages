from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.routers import posts, dictionary, tokens, stones, decode

Base.metadata.create_all(bind=engine)

app = FastAPI(title="STONEBREAKER", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(posts.router, prefix="/api/posts", tags=["posts"])
app.include_router(dictionary.router, prefix="/api/dictionary", tags=["dictionary"])
app.include_router(tokens.router, prefix="/api/tokens", tags=["tokens"])
app.include_router(stones.router, prefix="/api/stones", tags=["stones"])
app.include_router(decode.router, prefix="/api/decode", tags=["decode"])


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "STONEBREAKER"}
