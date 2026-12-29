from django.shortcuts import render, get_object_or_404
from django.db.models import Q
from django.core.paginator import Paginator
from decimal import Decimal, InvalidOperation

from .models import Product, Category


def product_list(request):

    products = Product.objects.filter(
        status="APPROVED", artisan__verification_status="APPROVED"
    ).select_related("artisan", "artisan__user", "category")

    categories = Category.objects.all()

    # Search
    search_query = request.GET.get("q", "").strip()

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(category__name__icontains=search_query)
            | Q(artisan__user__username__icontains=search_query)
        )

    # Category filtering
    category_id = request.GET.get("category", "")

    if category_id:
        products = products.filter(category_id=category_id)

    # Minimum price filtering
    min_price = request.GET.get("min_price", "").strip()

    if min_price:
        try:
            min_value = Decimal(min_price)
            if min_value >= 0:
                products = products.filter(price__gte=min_value)
            else:
                min_price = ""
        except InvalidOperation:
            min_price = ""

    # Maximum price filtering
    max_price = request.GET.get("max_price", "").strip()

    if max_price:
        try:
            max_value = Decimal(max_price)
            if max_value >= 0:
                products = products.filter(price__lte=max_value)
            else:
                max_price = ""
        except InvalidOperation:
            max_price = ""

    # Sorting
    sort_by = request.GET.get("sort", "newest")

    sorting_options = {
        "newest": "-created_at",
        "oldest": "created_at",
        "price_low": "price",
        "price_high": "-price",
        "name": "name",
    }

    products = products.order_by(sorting_options.get(sort_by, "-created_at"))

    # Pagination
    paginator = Paginator(products, 12)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "products": page_obj,
        "page_obj": page_obj,
        "categories": categories,
        "search_query": search_query,
        "selected_category": category_id,
        "min_price": min_price,
        "max_price": max_price,
        "sort_by": sort_by,
    }

    return render(request, "products/product_list.html", context)


def product_detail(request, pk):

    product = get_object_or_404(
        Product.objects.select_related("artisan", "artisan__user", "category"),
        pk=pk,
        status="APPROVED",
        artisan__verification_status="APPROVED",
    )

    return render(request, "products/product_detail.html", {"product": product})
