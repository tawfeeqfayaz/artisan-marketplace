from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Q
from django.core.paginator import Paginator
from decimal import Decimal, InvalidOperation

from accounts.modes import is_buyer_mode, is_seller_mode
from .models import Product, Category
from orders.models import WishlistItem


def product_list(request):

    if is_seller_mode(request):
        messages.warning(
            request,
            "Switch to Buyer Mode to browse and buy from other artisans.",
        )
        return redirect("dashboard")

    products = Product.objects.filter(
        status="APPROVED", artisan__verification_status="APPROVED"
    ).select_related("artisan", "artisan__user", "category").prefetch_related("images")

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

    # Pagination (6 products per page)
    paginator = Paginator(products, 6)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    elided_page_range = paginator.get_elided_page_range(
        page_obj.number, on_each_side=1, on_ends=1
    )

    wishlisted_product_ids = set()
    if is_buyer_mode(request):
        wishlisted_product_ids = set(
            WishlistItem.objects.filter(
                wishlist__user=request.user,
                product_id__in=[p.id for p in page_obj],
            ).values_list("product_id", flat=True)
        )

    context = {
        "products": page_obj,
        "page_obj": page_obj,
        "elided_page_range": elided_page_range,
        "ellipsis": paginator.ELLIPSIS,
        "categories": categories,
        "search_query": search_query,
        "selected_category": category_id,
        "min_price": min_price,
        "max_price": max_price,
        "sort_by": sort_by,
        "wishlisted_product_ids": wishlisted_product_ids,
    }

    return render(request, "products/product_list.html", context)


def product_detail(request, pk):

    if is_seller_mode(request):
        messages.warning(
            request,
            "Switch to Buyer Mode to browse and buy from other artisans.",
        )
        return redirect("dashboard")

    product = get_object_or_404(
        Product.objects.select_related(
            "artisan", "artisan__user", "category"
        ).prefetch_related("images"),
        pk=pk,
        status="APPROVED",
        artisan__verification_status="APPROVED",
    )

    in_wishlist = False
    if is_buyer_mode(request):
        in_wishlist = WishlistItem.objects.filter(
            wishlist__user=request.user, product=product
        ).exists()

    more_from_studio = list(
        Product.objects.filter(
            artisan=product.artisan,
            status="APPROVED",
        )
        .exclude(pk=product.pk)
        .select_related("category")
        .order_by("-created_at")[:3]
    )

    return render(
        request,
        "products/product_detail.html",
        {
            "product": product,
            "gallery_images": product.gallery_images_data,
            "in_wishlist": in_wishlist,
            "more_from_studio": more_from_studio,
        },
    )
