from typing import List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from database import get_productos_collection
from schemas import CategoriaProducto, ProductoCreate, ProductoOut, ProductoUpdate, UsuarioOut
from security import require_admin

router = APIRouter(prefix="/api/productos", tags=["Productos"])

DEMO_PRODUCTS = [
    {
        "nombre": "NVIDIA GeForce RTX 4080 SUPER 16GB",
        "categoria": "GPU",
        "precio": 1099.99,
        "stock": 8,
        "descripcion": "Tarjeta gráfica Ada Lovelace de 16GB GDDR6X con DLSS 3.5, Ray Tracing de 3ra generación y refrigeración triple ventilador.",
        "imagen_url": "https://images.unsplash.com/photo-1591488320449-011701bb6704?auto=format&fit=crop&w=900&q=80",
    },
    {
        "nombre": "AMD Radeon RX 7900 XTX 24GB",
        "categoria": "GPU",
        "precio": 949.50,
        "stock": 6,
        "descripcion": "Arquitectura RDNA 3 con 24GB GDDR6 diseñada para gaming 4K nativo y creación de contenido intensiva.",
        "imagen_url": "https://images.unsplash.com/photo-1587202372775-e229f172b9d7?auto=format&fit=crop&w=900&q=80",
    },
    {
        "nombre": "AMD Ryzen 9 7950X3D",
        "categoria": "CPU",
        "precio": 649.00,
        "stock": 14,
        "descripcion": "16 núcleos, 32 hilos, tecnología 3D V-Cache de 144MB para máximo rendimiento en juegos y compilación.",
        "imagen_url": "https://images.unsplash.com/photo-1591799264318-7e6ef8ddb7ea?auto=format&fit=crop&w=900&q=80",
    },
    {
        "nombre": "Intel Core i9-14900K",
        "categoria": "CPU",
        "precio": 589.99,
        "stock": 10,
        "descripcion": "24 núcleos (8P + 16E) hasta 6.0 GHz Turbo Boost, soporte DDR5 y PCIe 5.0.",
        "imagen_url": "https://images.unsplash.com/photo-1555617981-dac3880eac6e?auto=format&fit=crop&w=900&q=80",
    },
    {
        "nombre": "Teclado Mecánico TechGear Apex 75% RGB",
        "categoria": "Periférico",
        "precio": 139.90,
        "stock": 25,
        "descripcion": "Switches magnéticos hot-swap, chasis de aluminio CNC, conectividad trimodo y retroiluminación RGB por tecla.",
        "imagen_url": "https://images.unsplash.com/photo-1618384887929-16ec33fab9ef?auto=format&fit=crop&w=900&q=80",
    },
    {
        "nombre": "Mouse Wireless Pro 26K DPI Ultra-Light",
        "categoria": "Periférico",
        "precio": 89.99,
        "stock": 30,
        "descripcion": "Peso pluma de 54g, sensor óptico 26.000 DPI, polling rate 4000Hz y batería de hasta 90 horas.",
        "imagen_url": "https://images.unsplash.com/photo-1527814050087-3793815479db?auto=format&fit=crop&w=900&q=80",
    },
    {
        "nombre": "PC Gamer TechGear Titan X (RTX 4080 + Ryzen 9)",
        "categoria": "PC",
        "precio": 2799.00,
        "stock": 4,
        "descripcion": "Equipo ensamblado listo para competir: Ryzen 9 7950X3D, RTX 4080 SUPER, 64GB DDR5 6000MHz, SSD NVMe 2TB y líquida 360mm.",
        "imagen_url": "https://images.unsplash.com/photo-1587202372634-32705e3bf49c?auto=format&fit=crop&w=900&q=80",
    },
    {
        "nombre": "Workstation TechGear Pulse Pro",
        "categoria": "PC",
        "precio": 1899.00,
        "stock": 5,
        "descripcion": "Estación de trabajo silenciosa con Intel Core i9-14900K, 32GB DDR5, SSD Gen4 2TB y GPU dedicada para IA y render 3D.",
        "imagen_url": "https://images.unsplash.com/photo-1593640408182-31c70c8268f5?auto=format&fit=crop&w=900&q=80",
    },
]


def _serialize_producto(doc: dict) -> ProductoOut:
    return ProductoOut(
        id=str(doc["_id"]),
        nombre=doc["nombre"],
        categoria=doc["categoria"],
        precio=float(doc["precio"]),
        stock=int(doc["stock"]),
        descripcion=doc["descripcion"],
        imagen_url=doc.get("imagen_url") or "",
    )


def _validate_object_id(producto_id: str) -> ObjectId:
    if not ObjectId.is_valid(producto_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El ID de producto no tiene un formato ObjectId válido.",
        )
    return ObjectId(producto_id)


@router.get("", response_model=List[ProductoOut])
async def list_productos(
    categoria: Optional[CategoriaProducto] = Query(default=None, description="Filtrar por categoría"),
    q: Optional[str] = Query(default=None, description="Buscar por nombre o descripción"),
):
    """Lista todos los productos del catálogo con filtros opcionales."""
    productos_col = get_productos_collection()
    filtro: dict = {}

    if categoria:
        filtro["categoria"] = categoria
    if q and q.strip():
        filtro["$or"] = [
            {"nombre": {"$regex": q.strip(), "$options": "i"}},
            {"descripcion": {"$regex": q.strip(), "$options": "i"}},
        ]

    cursor = productos_col.find(filtro).sort("_id", -1)
    docs = await cursor.to_list(length=500)
    return [_serialize_producto(doc) for doc in docs]


@router.post("/seed", response_model=List[ProductoOut], status_code=status.HTTP_201_CREATED)
async def seed_productos_demo(_admin: UsuarioOut = Depends(require_admin)):
    """Inserta productos hardware de ejemplo (solo Admin) si no existen por nombre."""
    productos_col = get_productos_collection()
    inserted: List[ProductoOut] = []

    for item in DEMO_PRODUCTS:
        exists = await productos_col.find_one({"nombre": item["nombre"]})
        if not exists:
            res = await productos_col.insert_one(dict(item))
            created = await productos_col.find_one({"_id": res.inserted_id})
            if created:
                inserted.append(_serialize_producto(created))

    return inserted


@router.get("/{producto_id}", response_model=ProductoOut)
async def get_producto(producto_id: str):
    """Obtiene el detalle de un producto por su ID."""
    oid = _validate_object_id(producto_id)
    productos_col = get_productos_collection()
    doc = await productos_col.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado.")
    return _serialize_producto(doc)


@router.post("", response_model=ProductoOut, status_code=status.HTTP_201_CREATED)
async def create_producto(
    payload: ProductoCreate,
    _admin: UsuarioOut = Depends(require_admin),
):
    """Crea un nuevo producto en el catálogo (requiere rol admin)."""
    productos_col = get_productos_collection()
    data = payload.model_dump()
    result = await productos_col.insert_one(data)
    created = await productos_col.find_one({"_id": result.inserted_id})
    return _serialize_producto(created)


@router.put("/{producto_id}", response_model=ProductoOut)
async def update_producto(
    producto_id: str,
    payload: ProductoUpdate,
    _admin: UsuarioOut = Depends(require_admin),
):
    """Actualiza un producto existente (requiere rol admin)."""
    oid = _validate_object_id(producto_id)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debes enviar al menos un campo para actualizar.",
        )

    productos_col = get_productos_collection()
    result = await productos_col.update_one({"_id": oid}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado.")

    updated = await productos_col.find_one({"_id": oid})
    return _serialize_producto(updated)


@router.delete("/{producto_id}", status_code=status.HTTP_200_OK)
async def delete_producto(
    producto_id: str,
    _admin: UsuarioOut = Depends(require_admin),
):
    """Elimina un producto del catálogo (requiere rol admin)."""
    oid = _validate_object_id(producto_id)
    productos_col = get_productos_collection()
    result = await productos_col.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado.")
    return {"message": "Producto eliminado correctamente.", "id": producto_id}
