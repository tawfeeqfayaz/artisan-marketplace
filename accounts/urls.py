from django.urls import path

from . import views

urlpatterns = [
    path("register/customer/", views.customer_register, name="customer_register"),
    path("sell/", views.artisan_get_started, name="artisan_get_started"),
    path("register/artisan/", views.artisan_register, name="artisan_register"),
    path(
        "register/artisan/thank-you/",
        views.artisan_thank_you,
        name="artisan_thank_you",
    ),
    path("login/", views.user_login, name="login"),
    path("logout/", views.user_logout, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("following/", views.followed_artisans, name="followed_artisans"),
    path("profile/", views.profile_settings, name="profile_settings"),
    path("profile/addresses/add/", views.add_saved_address, name="add_saved_address"),
    path(
        "profile/addresses/<int:pk>/default/",
        views.set_default_address,
        name="set_default_address",
    ),
    path(
        "profile/addresses/<int:pk>/delete/",
        views.delete_saved_address,
        name="delete_saved_address",
    ),
    path("switch-mode/", views.switch_mode, name="switch_mode"),
]
