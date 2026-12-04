from collections import Counter
from datetime import datetime, timezone
from typing import List

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from database import get_pedidos_collection, get_productos_collection
from schemas import PedidoCreate, PedidoEstadoUpdate, PedidoItemDetalle, PedidoOut, UsuarioOut
from security import get_current_user, require_admin

router = APIRouter(prefix="/api/pedidos", tags=["Pedidos"])


def _serialize_pedido(doc: dict) -> PedidoOut:
    return PedidoOut(
        id=str(doc["_id"]),
        usuario_id=doc["usuario_id"],
        username=doc.get("username"),
        productos_ids=doc["productos_ids"],
        items_detalle=doc.get("items_detalle", []),
        total=round(float(doc["total"]), 2),
        estado=doc.get("estado", "pendiente"),
        created_at=doc.get("created_at"),
    )


@router.post("", response_model=PedidoOut, status_code=status.HTTP_201_CREATED)
async def create_pedido(
    payload: PedidoCreate,
    current_user: UsuarioOut = Depends(get_current_user),
):
    """Crea un pedido validando existencias, calculando el total en servidor y descontando stock."""
    productos_col = get_productos_collection()
    pedidos_col = get_pedidos_collection()

    cantidades = Counter(payload.productos_ids)
    object_ids: List[ObjectId] = []
    for pid in cantidades:
        if not ObjectId.is_valid(pid):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"ID de producto inválido: {pid}",
            )
        object_ids.append(ObjectId(pid))

    docs = await productos_col.find({"_id": {"$in": object_ids}}).to_list(length=len(object_ids))
    docs_by_id = {str(doc["_id"]): doc for doc in docs}

    items_detalle: List[PedidoItemDetalle] = []
    total = 0.0

    for pid, qty in cantidades.items():
        prod = docs_by_id.get(pid)
        if not prod:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"El producto con ID '{pid}' no existe.",
            )
        if int(prod["stock"]) < qty:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Stock insuficiente para '{prod['nombre']}'. "
                    f"Disponible: {prod['stock']}, solicitado: {qty}."
                ),
            )
        precio_unitario = float(prod["precio"])
        subtotal = round(precio_unitario * qty, 2)
        total += subtotal
        items_detalle.append(
            PedidoItemDetalle(
                producto_id=pid,
                nombre=prod["nombre"],
                categoria=prod["categoria"],
                precio_unitario=precio_unitario,
                cantidad=qty,
                subtotal=subtotal,
            )
        )

    # Descontar stock de cada producto
    for pid, qty in cantidades.items():
        await productos_col.update_one(
            {"_id": ObjectId(pid), "stock": {"$gte": qty}},
            {"$inc": {"stock": -qty}},
        )

    pedido_doc = {
        "usuario_id": current_user.id,
        "username": current_user.username,
        "productos_ids": payload.productos_ids,
        "items_detalle": [item.model_dump() for item in items_detalle],
        "total": round(total, 2),
        "estado": "pendiente",
        "created_at": datetime.now(timezone.utc),
    }

    result = await pedidos_col.insert_one(pedido_doc)
    created = await pedidos_col.find_one({"_id": result.inserted_id})
    return _serialize_pedido(created)


@router.get("", response_model=List[PedidoOut])
async def list_pedidos(current_user: UsuarioOut = Depends(get_current_user)):
    """Lista los pedidos: el admin ve todos; el cliente ve solo los propios."""
    pedidos_col = get_pedidos_collection()
    filtro = {} if current_user.rol == "admin" else {"usuario_id": current_user.id}
    docs = await pedidos_col.find(filtro).sort("created_at", -1).to_list(length=500)
    return [_serialize_pedido(doc) for doc in docs]


@router.get("/{pedido_id}", response_model=PedidoOut)
async def get_pedido(
    pedido_id: str,
    current_user: UsuarioOut = Depends(get_current_user),
):
    """Obtiene el detalle de un pedido (solo dueño o admin)."""
    if not ObjectId.is_valid(pedido_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID de pedido inválido.")

    pedidos_col = get_pedidos_collection()
    doc = await pedidos_col.find_one({"_id": ObjectId(pedido_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido no encontrado.")

    if current_user.rol != "admin" and doc["usuario_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para ver este pedido.",
        )
    return _serialize_pedido(doc)


@router.patch("/{pedido_id}/estado", response_model=PedidoOut)
async def update_estado_pedido(
    pedido_id: str,
    payload: PedidoEstadoUpdate,
    _admin: UsuarioOut = Depends(require_admin),
):
    """Actualiza el estado de un pedido (solo admin)."""
    if not ObjectId.is_valid(pedido_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID de pedido inválido.")

    pedidos_col = get_pedidos_collection()
    result = await pedidos_col.update_one(
        {"_id": ObjectId(pedido_id)},
        {"$set": {"estado": payload.estado}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido no encontrado.")

    updated = await pedidos_col.find_one({"_id": ObjectId(pedido_id)})
    return _serialize_pedido(updated)
