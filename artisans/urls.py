from django.urls import path

from . import views

urlpatterns = [
    path("listings/", views.artisan_listings, name="artisan_listings"),
    path(
        "listings/new/",
        views.artisan_listing_create,
        name="artisan_listing_create",
    ),
    path(
        "listings/<int:pk>/edit/",
        views.artisan_listing_edit,
        name="artisan_listing_edit",
    ),
    path(
        "listings/<int:pk>/stock/",
        views.artisan_listing_stock,
        name="artisan_listing_stock",
    ),
    path(
        "listings/<int:pk>/delete/",
        views.artisan_listing_delete,
        name="artisan_listing_delete",
    ),
    path("earnings/", views.artisan_earnings, name="artisan_earnings"),
    path("profile/", views.artisan_profile, name="artisan_profile"),
    path(
        "profile/edit/",
        views.artisan_profile_edit,
        name="artisan_profile_edit",
    ),
    path(
        "profile/listings/<int:pk>/toggle/",
        views.artisan_profile_toggle_listing,
        name="artisan_profile_toggle_listing",
    ),
    path(
        "messages/<int:pk>/reply/",
        views.artisan_message_reply,
        name="artisan_message_reply",
    ),
    path(
        "messages/<int:pk>/read/",
        views.artisan_message_read,
        name="artisan_message_read",
    ),
]
