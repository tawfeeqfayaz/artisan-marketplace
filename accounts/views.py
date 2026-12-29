from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction

from .forms import CustomerRegistrationForm, ArtisanRegistrationForm

from .models import User


def customer_register(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        form = CustomerRegistrationForm(request.POST)

        if form.is_valid():

            user = form.save()

            login(request, user)

            messages.success(
                request, "Your customer account has been created successfully."
            )

            return redirect("dashboard")

    else:
        form = CustomerRegistrationForm()

    return render(request, "accounts/customer_register.html", {"form": form})


def artisan_register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = ArtisanRegistrationForm(request.POST, request.FILES)

        if form.is_valid():
            with transaction.atomic():
                user = form.save()

            login(request, user)

            messages.success(
                request, "Your artisan application has been submitted for verification."
            )

            return redirect("dashboard")

    else:
        form = ArtisanRegistrationForm()

    return render(request, "accounts/artisan_register.html", {"form": form})


def user_login(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():

            user = form.get_user()

            login(request, user)

            return redirect("dashboard")

    else:
        form = AuthenticationForm()

    return render(request, "accounts/login.html", {"form": form})


@login_required
def dashboard(request):

    if request.user.is_superuser:
        return redirect("/admin/")

    if request.user.role == User.Role.ARTISAN:

        return render(request, "accounts/artisan_dashboard.html")

    return render(request, "accounts/customer_dashboard.html")


def user_logout(request):

    if request.method == "POST":
        logout(request)

    return redirect("home")
