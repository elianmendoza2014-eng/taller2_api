from django.conf import settings


def techgear_context(request):
    usuario = request.session.get("usuario")
    token = request.session.get("access_token")
    cart = request.session.get("cart", {})
    cart_count = sum(int(qty) for qty in cart.values()) if isinstance(cart, dict) else 0

    return {
        "usuario": usuario,
        "is_authenticated": bool(token and usuario),
        "is_admin": bool(token and usuario and usuario.get("rol") == "admin"),
        "cart_count": cart_count,
        "api_docs_url": f"{settings.API_BASE_URL}/docs",
    }
