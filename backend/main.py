"""FastAPI application entrypoint for Swiggy Campus Collective (Stage 3)."""

import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.auth import router as auth_router
from backend.budget import router as budget_router
from backend.cart import router as cart_router
from backend.database import init_db
from backend.food_memory import router as food_memory_router
from backend.groups import router as groups_router
from backend.orders import router as orders_router
from backend.recommendations import router as recommendations_router

load_dotenv()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema on startup."""
    init_db()
    yield


app = FastAPI(
    title="Swiggy Campus Collective API",
    description=(
        "Local Stage 3 prototype API for campus group food ordering, Group Food Memory, "
        "Budget Intelligence, C++17/pybind11 recommendations, and simulated collective rewards. "
        "Uses seeded demo data."
    ),
    version="0.3.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
allowed_origins = [
    frontend_origin,
    "http://127.0.0.1:5173",
    "http://localhost:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(allowed_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str | int]:
    """Return service health status."""
    return {
        "status": "ok",
        "app": "Swiggy Campus Collective",
        "stage": 3,
    }


app.include_router(auth_router)
app.include_router(groups_router)
app.include_router(cart_router)
app.include_router(budget_router)
app.include_router(orders_router)
app.include_router(food_memory_router)
app.include_router(recommendations_router)
