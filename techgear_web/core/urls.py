from django.urls import path
from core import views

urlpatterns = [
    # Catálogo y Cliente
    path("", views.catalog_view, name="catalog"),
    path("producto/<str:producto_id>/", views.product_detail_view, name="product_detail"),
    path("carrito/", views.cart_view, name="cart"),
    path("carrito/agregar/<str:producto_id>/", views.cart_add_view, name="cart_add"),
    path("carrito/actualizar/<str:producto_id>/", views.cart_update_view, name="cart_update"),
    path("carrito/vaciar/", views.cart_clear_view, name="cart_clear"),
    path("carrito/checkout/", views.checkout_view, name="checkout"),
    path("mis-pedidos/", views.my_orders_view, name="my_orders"),
    # Autenticación
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    # Dashboard Admin (CRUD Productos + Pedidos)
    path("panel/", views.admin_dashboard_view, name="admin_dashboard"),
    path("panel/productos/nuevo/", views.admin_product_create_view, name="admin_product_create"),
    path(
        "panel/productos/<str:producto_id>/editar/",
        views.admin_product_edit_view,
        name="admin_product_edit",
    ),
    path(
        "panel/productos/<str:producto_id>/eliminar/",
        views.admin_product_delete_view,
        name="admin_product_delete",
    ),
    path("panel/productos/seed/", views.admin_seed_products_view, name="admin_seed_products"),
    path(
        "panel/pedidos/<str:pedido_id>/estado/",
        views.admin_order_status_view,
        name="admin_order_status",
    ),
]
