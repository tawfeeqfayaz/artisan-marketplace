from django.shortcuts import render

from products.models import Product, Category
from artisans.models import Artisan


def home(request):

    categories = Category.objects.all()

    featured_products = (
        Product.objects.filter(
            status="APPROVED", artisan__verification_status="APPROVED"
        )
        .select_related("artisan", "artisan__user", "category")
        .order_by("-created_at")[:8]
    )

    featured_artisans = (
        Artisan.objects.filter(verification_status="APPROVED")
        .select_related("user")
        .order_by("-created_at")[:4]
    )

    context = {
        "categories": categories,
        "featured_products": featured_products,
        "featured_artisans": featured_artisans,
    }

    return render(request, "home.html", context)
