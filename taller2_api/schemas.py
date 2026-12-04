from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

RolUsuario = Literal["admin", "cliente"]
CategoriaProducto = Literal["GPU", "CPU", "Periférico", "PC"]
EstadoPedido = Literal["pendiente", "pagado", "enviado", "entregado", "cancelado"]


# =========================
# USUARIOS Y AUTENTICACIÓN
# =========================

class UsuarioBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, examples=["gamer_pro"])
    rol: RolUsuario = Field(default="cliente", examples=["cliente"])


class UsuarioCreate(UsuarioBase):
    password: str = Field(..., min_length=6, max_length=128, examples=["TechGear2025!"])


class UsuarioDB(UsuarioBase):
    """Modelo completo tal como se persiste en MongoDB."""
    id: str
    password_hash: str


class UsuarioOut(UsuarioBase):
    """Modelo seguro devuelto por la API (sin password_hash)."""
    id: str


class LoginRequest(BaseModel):
    username: str = Field(..., examples=["gamer_pro"])
    password: str = Field(..., examples=["TechGear2025!"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut


# =========================
# PRODUCTOS
# =========================

class ProductoBase(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=120, examples=["NVIDIA GeForce RTX 4080 SUPER"])
    categoria: CategoriaProducto = Field(..., examples=["GPU"])
    precio: float = Field(..., gt=0, examples=[1099.99])
    stock: int = Field(..., ge=0, examples=[12])
    descripcion: str = Field(..., min_length=5, max_length=1500, examples=["16GB GDDR6X, arquitectura Ada Lovelace, Ray Tracing 3ra Gen."])
    imagen_url: str = Field(
        default="https://images.unsplash.com/photo-1591488320449-011701bb6704?auto=format&fit=crop&w=800&q=80",
        examples=["https://images.unsplash.com/photo-1591488320449-011701bb6704?auto=format&fit=crop&w=800&q=80"],
    )


class ProductoCreate(ProductoBase):
    pass


class ProductoUpdate(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=2, max_length=120)
    categoria: Optional[CategoriaProducto] = None
    precio: Optional[float] = Field(default=None, gt=0)
    stock: Optional[int] = Field(default=None, ge=0)
    descripcion: Optional[str] = Field(default=None, min_length=5, max_length=1500)
    imagen_url: Optional[str] = None


class ProductoOut(ProductoBase):
    id: str


# =========================
# PEDIDOS
# =========================

class PedidoItemDetalle(BaseModel):
    producto_id: str
    nombre: str
    categoria: str
    precio_unitario: float
    cantidad: int
    subtotal: float


class PedidoCreate(BaseModel):
    productos_ids: List[str] = Field(
        ...,
        min_length=1,
        description="Lista de IDs de productos (puede repetir un ID para indicar cantidad > 1).",
        examples=[["675000000000000000000001", "675000000000000000000002"]],
    )


class PedidoEstadoUpdate(BaseModel):
    estado: EstadoPedido = Field(..., examples=["pagado"])


class PedidoOut(BaseModel):
    id: str
    usuario_id: str
    username: Optional[str] = None
    productos_ids: List[str]
    items_detalle: List[PedidoItemDetalle] = Field(default_factory=list)
    total: float
    estado: EstadoPedido = "pendiente"
    created_at: Optional[datetime] = None
