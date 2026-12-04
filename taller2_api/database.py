import logging
from typing import Optional

import certifi
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection, AsyncIOMotorDatabase
from pymongo.server_api import ServerApi

from config import get_settings

logger = logging.getLogger("techgear.database")


class MongoManager:
    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None


mongo = MongoManager()


async def connect_to_mongo() -> None:
    """Inicializa el cliente asíncrono de Motor hacia MongoDB Atlas."""
    settings = get_settings()
    uri = settings.MONGODB_URI

    client_kwargs: dict = {
        "server_api": ServerApi("1"),
        "serverSelectionTimeoutMS": 5000,
        "connectTimeoutMS": 5000,
    }
    if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower():
        client_kwargs["tlsCAFile"] = certifi.where()

    mongo.client = AsyncIOMotorClient(uri, **client_kwargs)
    mongo.db = mongo.client[settings.MONGODB_DB_NAME]

    try:
        await mongo.client.admin.command("ping")
        await mongo.db["usuarios"].create_index("username", unique=True)
        await mongo.db["productos"].create_index("categoria")
        await mongo.db["pedidos"].create_index("usuario_id")
        logger.info("Conectado exitosamente a MongoDB Atlas (BD: %s)", settings.MONGODB_DB_NAME)
    except Exception as exc:
        logger.warning(
            "No se pudo verificar la conexión inicial con MongoDB Atlas (%s). "
            "Verifica tu variable MONGODB_URI en taller2_api/.env.",
            exc,
        )


async def close_mongo_connection() -> None:
    """Cierra la conexión con MongoDB Atlas al detener FastAPI."""
    if mongo.client is not None:
        mongo.client.close()
        mongo.client = None
        mongo.db = None
        logger.info("Conexión a MongoDB Atlas cerrada.")


def get_database() -> AsyncIOMotorDatabase:
    if mongo.db is None:
        raise RuntimeError("La base de datos MongoDB no está inicializada.")
    return mongo.db


def get_usuarios_collection() -> AsyncIOMotorCollection:
    return get_database()["usuarios"]


def get_productos_collection() -> AsyncIOMotorCollection:
    return get_database()["productos"]


def get_pedidos_collection() -> AsyncIOMotorCollection:
    return get_database()["pedidos"]


async def ping_mongo() -> bool:
    if mongo.client is None:
        return False
    try:
        await mongo.client.admin.command("ping")
        return True
    except Exception:
        return False
