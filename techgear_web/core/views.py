from typing import Any, Dict, List, Optional

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from core.api_client import APIError, api_client

CATEGORIAS = ["GPU", "CPU", "Periférico", "PC"]
ESTADOS_PEDIDO = ["pendiente", "pagado", "enviado", "entregado", "cancelado"]


def _get_token(request: HttpRequest) -> Optional[str]:
    return request.session.get("access_token")


def _is_admin(request: HttpRequest) -> bool:
    usuario = request.session.get("usuario")
    return bool(_get_token(request) and usuario and usuario.get("rol") == "admin")


def _handle_auth_error(request: HttpRequest, err: APIError) -> None:
    if err.status_code == 401:
        request.session.pop("access_token", None)
        request.session.pop("usuario", None)
    messages.error(request, err.message)


def _parse_product_form(post_data) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
    nombre = post_data.get("nombre", "").strip()
    categoria = post_data.get("categoria", "").strip()
    descripcion = post_data.get("descripcion", "").strip()
    imagen_url = post_data.get("imagen_url", "").strip()

    if not nombre or len(nombre) < 2:
        return None, "El nombre debe tener al menos 2 caracteres."
    if categoria not in CATEGORIAS:
        return None, "Selecciona una categoría válida (GPU, CPU, Periférico o PC)."
    if not descripcion or len(descripcion) < 5:
        return None, "La descripción debe tener al menos 5 caracteres."

    try:
        precio = float(post_data.get("precio", "0"))
        if precio <= 0:
            return None, "El precio debe ser mayor a 0."
    except ValueError:
        return None, "Ingresa un precio numérico válido."

    try:
        stock = int(post_data.get("stock", "0"))
        if stock < 0:
            return None, "El stock no puede ser negativo."
    except ValueError:
        return None, "Ingresa una cantidad entera válida para el stock."

    payload: Dict[str, Any] = {
        "nombre": nombre,
        "categoria": categoria,
        "precio": round(precio, 2),
        "stock": stock,
        "descripcion": descripcion,
    }
    if imagen_url:
        payload["imagen_url"] = imagen_url
    return payload, None


# =========================
# AUTENTICACIÓN
# =========================

def login_view(request: HttpRequest) -> HttpResponse:
    if _get_token(request):
        return redirect("catalog")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        try:
            data = api_client.login(username=username, password=password)
            request.session["access_token"] = data["access_token"]
            request.session["usuario"] = data["usuario"]
            messages.success(
                request, f"Bienvenido de nuevo, {data['usuario']['username']}."
            )
            if data["usuario"].get("rol") == "admin":
                return redirect("admin_dashboard")
            return redirect("catalog")
        except APIError as err:
            messages.error(request, err.message)

    return render(request, "core/login.html")


def register_view(request: HttpRequest) -> HttpResponse:
    if _get_token(request):
        return redirect("catalog")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        rol = request.POST.get("rol", "cliente").strip()
        if rol not in ("cliente", "admin"):
            rol = "cliente"

        try:
            data = api_client.register(username=username, password=password, rol=rol)
            request.session["access_token"] = data["access_token"]
            request.session["usuario"] = data["usuario"]
            messages.success(
                request,
                f"Cuenta creada exitosamente como {rol.upper()}. ¡Bienvenido a TechGear!",
            )
            if rol == "admin":
                return redirect("admin_dashboard")
            return redirect("catalog")
        except APIError as err:
            messages.error(request, err.message)

    return render(request, "core/register.html")


def logout_view(request: HttpRequest) -> HttpResponse:
    request.session.pop("access_token", None)
    request.session.pop("usuario", None)
    messages.info(request, "Sesión cerrada correctamente.")
    return redirect("catalog")


# =========================
# CLIENTE: CATÁLOGO Y CARRITO
# =========================

def catalog_view(request: HttpRequest) -> HttpResponse:
    categoria = request.GET.get("categoria", "").strip()
    query = request.GET.get("q", "").strip()
    productos: List[Dict[str, Any]] = []
    api_error: Optional[str] = None

    try:
        productos = api_client.list_products(
            categoria=categoria if categoria in CATEGORIAS else None,
            query=query or None,
        )
    except APIError as err:
        api_error = err.message

    return render(
        request,
        "core/catalog.html",
        {
            "productos": productos,
            "categorias": CATEGORIAS,
            "categoria_activa": categoria,
            "query": query,
            "api_error": api_error,
        },
    )


def product_detail_view(request: HttpRequest, producto_id: str) -> HttpResponse:
    try:
        producto = api_client.get_product(producto_id)
    except APIError as err:
        messages.error(request, err.message)
        return redirect("catalog")

    return render(request, "core/product_detail.html", {"producto": producto})


def cart_add_view(request: HttpRequest, producto_id: str) -> HttpResponse:
    if request.method != "POST":
        return redirect("catalog")

    try:
        qty = max(1, int(request.POST.get("cantidad", "1")))
    except ValueError:
        qty = 1

    try:
        producto = api_client.get_product(producto_id)
    except APIError as err:
        messages.error(request, err.message)
        return redirect("catalog")

    cart: Dict[str, int] = dict(request.session.get("cart", {}))
    nueva_qty = int(cart.get(producto_id, 0)) + qty
    if nueva_qty > int(producto["stock"]):
        messages.warning(
            request,
            f"Stock máximo disponible para '{producto['nombre']}': {producto['stock']} uds.",
        )
        nueva_qty = int(producto["stock"])

    if nueva_qty > 0:
        cart[producto_id] = nueva_qty
        request.session["cart"] = cart
        messages.success(request, f"'{producto['nombre']}' agregado al carrito.")
    else:
        messages.error(request, f"'{producto['nombre']}' no tiene stock disponible.")

    next_url = request.POST.get("next") or "catalog"
    if next_url.startswith("/"):
        return redirect(next_url)
    return redirect("catalog")


def cart_update_view(request: HttpRequest, producto_id: str) -> HttpResponse:
    if request.method != "POST":
        return redirect("cart")

    action = request.POST.get("action", "")
    cart: Dict[str, int] = dict(request.session.get("cart", {}))

    if action == "remove":
        cart.pop(producto_id, None)
    elif action == "inc":
        cart[producto_id] = int(cart.get(producto_id, 0)) + 1
    elif action == "dec":
        actual = int(cart.get(producto_id, 0)) - 1
        if actual <= 0:
            cart.pop(producto_id, None)
        else:
            cart[producto_id] = actual

    request.session["cart"] = cart
    return redirect("cart")


def cart_clear_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        request.session["cart"] = {}
        messages.info(request, "Carrito vaciado.")
    return redirect("cart")


def cart_view(request: HttpRequest) -> HttpResponse:
    cart: Dict[str, int] = dict(request.session.get("cart", {}))
    items: List[Dict[str, Any]] = []
    total = 0.0
    api_error: Optional[str] = None

    if cart:
        try:
            all_products = api_client.list_products()
            products_by_id = {p["id"]: p for p in all_products}
            cleaned_cart: Dict[str, int] = {}

            for pid, qty in cart.items():
                prod = products_by_id.get(pid)
                if not prod:
                    continue
                qty_int = max(1, int(qty))
                cleaned_cart[pid] = qty_int
                subtotal = round(float(prod["precio"]) * qty_int, 2)
                total += subtotal
                items.append(
                    {
                        "producto": prod,
                        "cantidad": qty_int,
                        "subtotal": subtotal,
                        "sin_stock": qty_int > int(prod["stock"]),
                    }
                )

            if cleaned_cart != cart:
                request.session["cart"] = cleaned_cart
        except APIError as err:
            api_error = err.message

    return render(
        request,
        "core/cart.html",
        {
            "items": items,
            "total": round(total, 2),
            "api_error": api_error,
        },
    )


def checkout_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return redirect("cart")

    token = _get_token(request)
    if not token:
        messages.warning(request, "Inicia sesión para confirmar tu pedido.")
        return redirect("login")

    cart: Dict[str, int] = dict(request.session.get("cart", {}))
    if not cart:
        messages.warning(request, "Tu carrito está vacío.")
        return redirect("cart")

    productos_ids: List[str] = []
    for pid, qty in cart.items():
        productos_ids.extend([pid] * int(qty))

    try:
        pedido = api_client.create_order(token=token, productos_ids=productos_ids)
        request.session["cart"] = {}
        messages.success(
            request,
            f"¡Pedido #{pedido['id'][-6:].upper()} creado exitosamente por ${pedido['total']:.2f}!",
        )
        return redirect("my_orders")
    except APIError as err:
        _handle_auth_error(request, err)
        return redirect("cart")


def my_orders_view(request: HttpRequest) -> HttpResponse:
    token = _get_token(request)
    if not token:
        messages.warning(request, "Inicia sesión para consultar tus pedidos.")
        return redirect("login")

    pedidos: List[Dict[str, Any]] = []
    api_error: Optional[str] = None
    try:
        pedidos = api_client.list_orders(token=token)
    except APIError as err:
        if err.status_code == 401:
            _handle_auth_error(request, err)
            return redirect("login")
        api_error = err.message

    return render(
        request,
        "core/my_orders.html",
        {"pedidos": pedidos, "api_error": api_error},
    )


# =========================
# ADMIN: DASHBOARD Y CRUD
# =========================

def admin_dashboard_view(request: HttpRequest) -> HttpResponse:
    if not _is_admin(request):
        messages.error(request, "Acceso restringido: inicia sesión con una cuenta de administrador.")
        return redirect("login" if not _get_token(request) else "catalog")

    token = _get_token(request) or ""
    productos: List[Dict[str, Any]] = []
    pedidos: List[Dict[str, Any]] = []
    api_error: Optional[str] = None

    try:
        productos = api_client.list_products()
        pedidos = api_client.list_orders(token=token)
    except APIError as err:
        if err.status_code == 401:
            _handle_auth_error(request, err)
            return redirect("login")
        api_error = err.message

    total_stock = sum(int(p["stock"]) for p in productos)
    valor_inventario = round(sum(float(p["precio"]) * int(p["stock"]) for p in productos), 2)
    bajo_stock = sum(1 for p in productos if int(p["stock"]) <= 5)

    return render(
        request,
        "core/admin_dashboard.html",
        {
            "productos": productos,
            "pedidos": pedidos,
            "estados_pedido": ESTADOS_PEDIDO,
            "stats": {
                "total_productos": len(productos),
                "total_stock": total_stock,
                "valor_inventario": valor_inventario,
                "bajo_stock": bajo_stock,
                "total_pedidos": len(pedidos),
            },
            "api_error": api_error,
        },
    )


def admin_product_create_view(request: HttpRequest) -> HttpResponse:
    if not _is_admin(request):
        messages.error(request, "Solo administradores pueden crear productos.")
        return redirect("catalog")

    form_values: Dict[str, Any] = {}
    if request.method == "POST":
        form_values = request.POST.dict()
        payload, validation_error = _parse_product_form(request.POST)
        if validation_error:
            messages.error(request, validation_error)
        elif payload is not None:
            try:
                api_client.create_product(token=_get_token(request) or "", payload=payload)
                messages.success(request, f"Producto '{payload['nombre']}' creado correctamente.")
                return redirect("admin_dashboard")
            except APIError as err:
                _handle_auth_error(request, err)

    return render(
        request,
        "core/admin_product_form.html",
        {
            "modo": "crear",
            "categorias": CATEGORIAS,
            "producto": form_values,
        },
    )


def admin_product_edit_view(request: HttpRequest, producto_id: str) -> HttpResponse:
    if not _is_admin(request):
        messages.error(request, "Solo administradores pueden editar productos.")
        return redirect("catalog")

    try:
        producto = api_client.get_product(producto_id)
    except APIError as err:
        messages.error(request, err.message)
        return redirect("admin_dashboard")

    if request.method == "POST":
        payload, validation_error = _parse_product_form(request.POST)
        if validation_error:
            messages.error(request, validation_error)
            producto = {**producto, **request.POST.dict()}
        elif payload is not None:
            try:
                api_client.update_product(
                    token=_get_token(request) or "",
                    producto_id=producto_id,
                    payload=payload,
                )
                messages.success(request, f"Producto '{payload['nombre']}' actualizado.")
                return redirect("admin_dashboard")
            except APIError as err:
                _handle_auth_error(request, err)

    return render(
        request,
        "core/admin_product_form.html",
        {
            "modo": "editar",
            "categorias": CATEGORIAS,
            "producto": producto,
        },
    )


def admin_product_delete_view(request: HttpRequest, producto_id: str) -> HttpResponse:
    if not _is_admin(request):
        messages.error(request, "Solo administradores pueden eliminar productos.")
        return redirect("catalog")

    if request.method == "POST":
        try:
            api_client.delete_product(token=_get_token(request) or "", producto_id=producto_id)
            messages.success(request, "Producto eliminado del catálogo.")
        except APIError as err:
            _handle_auth_error(request, err)

    return redirect("admin_dashboard")


def admin_seed_products_view(request: HttpRequest) -> HttpResponse:
    if not _is_admin(request):
        messages.error(request, "Solo administradores pueden cargar el catálogo demo.")
        return redirect("catalog")

    if request.method == "POST":
        try:
            inserted = api_client.seed_products(token=_get_token(request) or "")
            if inserted:
                messages.success(
                    request,
                    f"Se cargaron {len(inserted)} productos hardware de ejemplo en MongoDB Atlas.",
                )
            else:
                messages.info(request, "Los productos demo ya existían en el catálogo.")
        except APIError as err:
            _handle_auth_error(request, err)

    return redirect("admin_dashboard")


def admin_order_status_view(request: HttpRequest, pedido_id: str) -> HttpResponse:
    if not _is_admin(request):
        messages.error(request, "Solo administradores pueden modificar pedidos.")
        return redirect("catalog")

    if request.method == "POST":
        nuevo_estado = request.POST.get("estado", "").strip()
        if nuevo_estado in ESTADOS_PEDIDO:
            try:
                api_client.update_order_status(
                    token=_get_token(request) or "",
                    pedido_id=pedido_id,
                    estado=nuevo_estado,
                )
                messages.success(request, f"Estado del pedido actualizado a '{nuevo_estado}'.")
            except APIError as err:
                _handle_auth_error(request, err)

    return redirect("admin_dashboard")
