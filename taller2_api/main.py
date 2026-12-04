import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from database import close_mongo_connection, connect_to_mongo, ping_mongo
from routers import auth, pedidos, productos

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()


settings = get_settings()

app = FastAPI(
    title="TechGear API",
    description=(
        "Microservicio REST con FastAPI y MongoDB Atlas para el sistema híbrido "
        "de compra/venta de hardware TechGear (GPUs, CPUs, Periféricos y PCs)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

cors_origins = settings.cors_origins_list
allow_all = "*" in cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all else cors_origins,
    allow_credentials=not allow_all,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(productos.router)
app.include_router(pedidos.router)


@app.get("/", tags=["Sistema"])
async def root():
    return {
        "service": "TechGear Hardware API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Sistema"])
async def health_check():
    db_ok = await ping_mongo()
    return {
        "status": "ok" if db_ok else "degraded",
        "mongodb_atlas": "connected" if db_ok else "disconnected",
    }
