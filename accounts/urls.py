from django.urls import path

from . import views

urlpatterns = [
    path("register/customer/", views.customer_register, name="customer_register"),
    path("register/artisan/", views.artisan_register, name="artisan_register"),
    path("login/", views.user_login, name="login"),
    path("logout/", views.user_logout, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
]
