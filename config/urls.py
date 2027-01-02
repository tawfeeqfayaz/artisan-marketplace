from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from artisans import views as artisan_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("seller/", include("artisans.urls")),
    path(
        "artisans/<int:pk>/",
        artisan_views.artisan_public_profile,
        name="artisan_public_profile",
    ),
    path(
        "artisans/<int:pk>/message/",
        artisan_views.artisan_send_message,
        name="artisan_send_message",
    ),
    path(
        "artisans/<int:pk>/follow/",
        artisan_views.artisan_toggle_follow,
        name="artisan_toggle_follow",
    ),
    path("products/", include("products.urls")),
    path("cart/", include("orders.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
