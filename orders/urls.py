from django.urls import path
from . import views

urlpatterns = [
    path("", views.cart_detail, name="cart_detail"),
    path("add/<int:product_id>/", views.add_to_cart, name="add_to_cart"),
    path("update/<int:item_id>/", views.update_cart_item, name="update_cart_item"),
    path("remove/<int:item_id>/", views.remove_cart_item, name="remove_cart_item"),
    path("wishlist/", views.wishlist_detail, name="wishlist_detail"),
    path(
        "wishlist/add/<int:product_id>/",
        views.add_to_wishlist,
        name="add_to_wishlist",
    ),
    path(
        "wishlist/remove/<int:item_id>/",
        views.remove_from_wishlist,
        name="remove_from_wishlist",
    ),
    path(
        "wishlist/move-to-cart/<int:item_id>/",
        views.move_to_cart,
        name="move_to_cart",
    ),
    path(
        "wishlist/move-all-to-cart/",
        views.move_all_to_cart,
        name="move_all_to_cart",
    ),
    path("checkout/", views.checkout, name="checkout"),
    path(
        "order/<int:order_id>/confirmed/",
        views.order_confirmation,
        name="order_confirmation",
    ),
    path("history/", views.order_history, name="order_history"),
    path("artisan-orders/", views.artisan_orders, name="artisan_orders"),
    path(
        "artisan-orders/update/<int:item_id>/",
        views.update_order_item_status,
        name="update_order_item_status",
    ),
]
