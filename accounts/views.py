from datetime import timedelta
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponseForbidden
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from artisans.models import Artisan, ArtisanFollow, ArtisanMessage
from artisans.views import get_studio_camera_roll as _get_studio_camera_roll
from orders.models import Order, OrderItem, WishlistItem
from products.models import Category, Product

from .forms import CustomerRegistrationForm, ArtisanRegistrationForm, EmailLoginForm
from .modes import BUYER_MODE, SELLER_MODE, get_active_mode, is_buyer_mode, is_seller_mode

from .models import SavedAddress, User


CRAFT_DISCIPLINE_OPTIONS = [
    "Ceramics",
    "Textiles",
    "Woodwork",
    "Fine Art",
    "Brass & Metal",
    "Natural Dye",
]


def _collector_sidebar_context(user):
    buyer_orders = Order.objects.filter(customer=user)
    buyer_items = OrderItem.objects.filter(order__customer=user)
    pieces_collected = (
        buyer_items.filter(item_status=OrderItem.ItemStatus.DELIVERED).aggregate(
            total=Sum("quantity")
        )["total"]
        or 0
    )
    active_shipments = (
        buyer_items.filter(item_status=OrderItem.ItemStatus.SHIPPED).count()
    )
    total_orders = buyer_orders.count()
    saved_count = WishlistItem.objects.filter(wishlist__user=user).count()
    followed_count = ArtisanFollow.objects.filter(user=user).count()
    default_address = SavedAddress.objects.filter(user=user, is_default=True).first()
    display_location = (
        user.city_region.strip()
        if user.city_region
        else (
            f"{default_address.city}, {default_address.state}"
            if default_address
            else ""
        )
    )
    return {
        "collector_pieces_collected": pieces_collected,
        "collector_active_shipments": active_shipments,
        "collector_total_orders": total_orders,
        "collector_saved_count": saved_count,
        "collector_followed_count": followed_count,
        "collector_display_location": display_location,
    }


def customer_register(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        form = CustomerRegistrationForm(request.POST)

        if form.is_valid():

            user = form.save()

            login(request, user)
            request.session["active_mode"] = BUYER_MODE

            messages.success(
                request, "Your customer account has been created successfully."
            )

            return redirect("dashboard")

    else:
        form = CustomerRegistrationForm()

    return render(request, "accounts/customer_register.html", {"form": form})


def artisan_get_started(request):
    return render(request, "accounts/artisan_get_started.html")


def artisan_register(request):
    if request.user.is_authenticated and request.user.role == User.Role.ARTISAN:
        return redirect("dashboard")

    initial_step = 1
    if request.method == "POST":
        form = ArtisanRegistrationForm(request.POST, request.FILES)

        if form.is_valid():
            with transaction.atomic():
                form.save()

            return redirect("artisan_thank_you")

        step_fields = {
            1: {"full_name", "email", "password", "confirm_password"},
            2: {"shop_name", "shop_description", "shop_category", "profile_image"},
            3: {"phone", "street", "city", "state", "country", "postal_code"},
            4: {"agree_terms"},
        }
        error_keys = set(form.errors.keys())
        for step_num in (1, 2, 3, 4):
            if error_keys & step_fields[step_num]:
                initial_step = step_num
                break

    else:
        form = ArtisanRegistrationForm()

    return render(
        request,
        "accounts/artisan_register.html",
        {"form": form, "initial_step": initial_step},
    )


def artisan_thank_you(request):
    return render(request, "accounts/artisan_thank_you.html")


def user_login(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    next_url = request.POST.get("next") or request.GET.get("next", "")

    if request.method == "POST":

        form = EmailLoginForm(request, data=request.POST)

        if form.is_valid():

            user = form.get_user()

            login(request, user)
            request.session["active_mode"] = (
                SELLER_MODE if user.role == User.Role.ARTISAN else BUYER_MODE
            )

            if form.cleaned_data.get("remember_me"):
                request.session.set_expiry(1209600)
            else:
                request.session.set_expiry(0)

            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)

            return redirect("dashboard")

    else:
        form = EmailLoginForm(request)

    return render(
        request,
        "accounts/login.html",
        {"form": form, "next": next_url},
    )


@login_required
def dashboard(request):

    if request.user.is_superuser:
        return redirect("/admin/")

    if is_seller_mode(request):
        now = timezone.localtime(timezone.now())
        hour = now.hour
        if hour < 12:
            greeting = "Good morning"
        elif hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"

        artisan = Artisan.objects.filter(user=request.user).first()
        products_qs = (
            Product.objects.filter(artisan=artisan) if artisan else Product.objects.none()
        )
        items_qs = (
            OrderItem.objects.filter(product__artisan=artisan)
            .select_related("order", "product", "order__customer")
            .order_by("-order__created_at")
            if artisan
            else OrderItem.objects.none()
        )

        # KPI metrics
        all_items = list(items_qs)
        current_month_sales = Decimal("0.00")
        delivered_count = 0
        awaiting_dispatch = []
        unique_buyers = set()

        for item in all_items:
            line_total = item.price * item.quantity
            unique_buyers.add(item.order.customer_id)
            if item.item_status == OrderItem.ItemStatus.DELIVERED:
                delivered_count += item.quantity
            if item.order.created_at.year == now.year and item.order.created_at.month == now.month:
                current_month_sales += line_total
            if item.item_status in (
                OrderItem.ItemStatus.PENDING,
                OrderItem.ItemStatus.PROCESSING,
            ):
                awaiting_dispatch.append(item)

        live_listings_count = products_qs.filter(
            status=Product.ProductStatus.APPROVED
        ).count()
        pending_listings_count = products_qs.filter(
            status=Product.ProductStatus.PENDING
        ).count()
        low_stock_products = list(
            products_qs.filter(stock_quantity__lte=3).order_by("stock_quantity", "name")
        )
        low_stock_count = len(low_stock_products)

        # 6-Month Bar Chart data
        months_data = []
        for offset in range(5, -1, -1):
            year = now.year
            month = now.month - offset
            while month <= 0:
                month += 12
                year -= 1
            m_label = timezone.datetime(year, month, 1).strftime("%b")
            m_total = Decimal("0.00")
            m_pieces = 0
            for item in all_items:
                created = timezone.localtime(item.order.created_at)
                if created.year == year and created.month == month:
                    m_total += item.price * item.quantity
                    m_pieces += item.quantity
            months_data.append(
                {
                    "label": m_label,
                    "total": float(m_total),
                    "total_display": int(round(m_total)),
                    "pieces": m_pieces,
                }
            )
        max_month = max((m["total"] for m in months_data), default=0) or 1
        six_month_total = int(round(sum(m["total"] for m in months_data)))
        for m in months_data:
            m["height_pct"] = max(6, int(round((m["total"] / max_month) * 100))) if m["total"] > 0 else 4

        # 4-Week Bar Chart data
        weeks_data = []
        for w_offset in range(3, -1, -1):
            end_dt = now - timedelta(days=w_offset * 7)
            start_dt = end_dt - timedelta(days=6)
            w_total = Decimal("0.00")
            w_pieces = 0
            for item in all_items:
                created = timezone.localtime(item.order.created_at)
                if start_dt.date() <= created.date() <= end_dt.date():
                    w_total += item.price * item.quantity
                    w_pieces += item.quantity
            weeks_data.append(
                {
                    "label": f"Wk {4 - w_offset}",
                    "total": float(w_total),
                    "total_display": int(round(w_total)),
                    "pieces": w_pieces,
                }
            )
        max_week = max((w["total"] for w in weeks_data), default=0) or 1
        four_week_total = int(round(sum(w["total"] for w in weeks_data)))
        for w in weeks_data:
            w["height_pct"] = max(6, int(round((w["total"] / max_week) * 100))) if w["total"] > 0 else 4

        context = {
            "artisan": artisan,
            "greeting": greeting,
            "month_label": now.strftime("%B").upper(),
            "current_month_sales": int(round(current_month_sales)),
            "delivered_count": delivered_count,
            "awaiting_dispatch_count": len(awaiting_dispatch),
            "fulfillment_queue": awaiting_dispatch[:3],
            "live_listings_count": live_listings_count,
            "pending_listings_count": pending_listings_count,
            "low_stock_products": low_stock_products[:4],
            "low_stock_count": low_stock_count,
            "unique_buyers_count": len(unique_buyers),
            "total_orders_count": len(all_items),
            "months_data": months_data,
            "six_month_total": six_month_total,
            "weeks_data": weeks_data,
            "four_week_total": four_week_total,
            "recent_buyer_orders": all_items[:2],
            "categories": Category.objects.all().order_by("name"),
            "studio_camera_roll": _get_studio_camera_roll(artisan),
            "seller_nav_active": "overview",
        }
        return render(request, "accounts/artisan_dashboard.html", context)

    # Buyer / Collector Overview dashboard
    buyer_ctx = _collector_sidebar_context(request.user)
    active_item = (
        OrderItem.objects.filter(order__customer=request.user)
        .exclude(item_status=OrderItem.ItemStatus.DELIVERED)
        .select_related("order", "product", "product__artisan", "product__artisan__user")
        .order_by("-order__created_at")
        .first()
    )
    if active_item:
        status_progress = {
            OrderItem.ItemStatus.PENDING: 1,
            OrderItem.ItemStatus.PROCESSING: 2,
            OrderItem.ItemStatus.SHIPPED: 3,
            OrderItem.ItemStatus.DELIVERED: 4,
        }
        active_item.progress_step = status_progress.get(active_item.item_status, 1)

    recent_saved = list(
        WishlistItem.objects.filter(wishlist__user=request.user)
        .select_related("product", "product__artisan", "product__artisan__user")
        .order_by("-created_at")[:2]
    )
    recent_messages = list(
        ArtisanMessage.objects.filter(sender=request.user)
        .select_related("artisan", "artisan__user")
        .order_by("-created_at")[:2]
    )
    distinct_studios = (
        OrderItem.objects.filter(order__customer=request.user)
        .values("product__artisan_id")
        .distinct()
        .count()
    )

    buyer_ctx.update(
        {
            "active_item": active_item,
            "recent_saved": recent_saved,
            "recent_messages": recent_messages,
            "distinct_studios": distinct_studios,
            "collector_active_tab": "overview",
        }
    )
    return render(request, "accounts/customer_dashboard.html", buyer_ctx)


@login_required
def followed_artisans(request):
    if not is_buyer_mode(request):
        return HttpResponseForbidden("Switch to Buyer Mode to view followed artisans.")

    from django.db.models import Count, Q

    buyer_ctx = _collector_sidebar_context(request.user)
    follows = list(
        ArtisanFollow.objects.filter(user=request.user)
        .select_related("artisan", "artisan__user")
        .annotate(
            approved_pieces_count=Count(
                "artisan__products",
                filter=Q(artisan__products__status=Product.ProductStatus.APPROVED),
            )
        )
        .order_by("-created_at")
    )
    buyer_ctx.update(
        {
            "follows": follows,
            "collector_active_tab": "following",
        }
    )
    return render(request, "accounts/followed_artisans.html", buyer_ctx)


@login_required
def profile_settings(request):
    if not is_buyer_mode(request):
        return redirect("artisan_profile")

    if request.method == "POST":
        full_name = (request.POST.get("full_name") or "").strip()
        email = (request.POST.get("email") or "").strip().lower()
        phone_number = (request.POST.get("phone_number") or "").strip()
        city_region = (request.POST.get("city_region") or "").strip()
        crafts = request.POST.getlist("favorite_crafts")
        studio_drops = request.POST.get("studio_drops_opt_in") == "on"

        if email and User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            messages.error(request, "Another account already uses this email address.")
        else:
            parts = full_name.split(None, 1)
            request.user.first_name = parts[0] if parts else ""
            request.user.last_name = parts[1] if len(parts) > 1 else ""
            if email:
                request.user.email = email
            request.user.phone_number = phone_number
            request.user.city_region = city_region
            request.user.favorite_crafts = ", ".join(c.strip() for c in crafts if c.strip())
            request.user.studio_drops_opt_in = studio_drops
            request.user.save()
            messages.success(request, "Your profile changes have been saved.")
        return redirect("profile_settings")

    buyer_ctx = _collector_sidebar_context(request.user)
    addresses = list(SavedAddress.objects.filter(user=request.user))
    selected_crafts = set(request.user.favorite_crafts_list)
    buyer_ctx.update(
        {
            "addresses": addresses,
            "craft_options": CRAFT_DISCIPLINE_OPTIONS,
            "selected_crafts": selected_crafts,
            "collector_active_tab": "profile",
        }
    )
    return render(request, "accounts/profile_settings.html", buyer_ctx)


@login_required
@require_POST
def add_saved_address(request):
    if not is_buyer_mode(request):
        return HttpResponseForbidden("Switch to Buyer Mode to manage addresses.")

    label = (request.POST.get("label") or "Home").strip()
    full_name = (
        request.POST.get("full_name") or request.user.get_full_name() or request.user.username
    ).strip()
    phone_number = (request.POST.get("phone_number") or request.user.phone_number or "").strip()
    street = (request.POST.get("street") or "").strip()
    city = (request.POST.get("city") or "").strip()
    state = (request.POST.get("state") or "").strip()
    postal_code = (request.POST.get("postal_code") or "").strip()
    is_default = request.POST.get("is_default") == "on"

    if not street or not city or not state or not postal_code:
        messages.error(request, "Please fill in all required address fields.")
        return redirect("profile_settings")

    has_any = SavedAddress.objects.filter(user=request.user).exists()
    if is_default or not has_any:
        SavedAddress.objects.filter(user=request.user, is_default=True).update(
            is_default=False
        )
        is_default = True

    SavedAddress.objects.create(
        user=request.user,
        label=label,
        full_name=full_name,
        phone_number=phone_number,
        street=street,
        city=city,
        state=state,
        postal_code=postal_code,
        is_default=is_default,
    )
    messages.success(request, f"Saved address '{label}'.")
    return redirect("profile_settings")


@login_required
@require_POST
def set_default_address(request, pk):
    if not is_buyer_mode(request):
        return HttpResponseForbidden("Switch to Buyer Mode to manage addresses.")

    address = get_object_or_404(SavedAddress, pk=pk, user=request.user)
    SavedAddress.objects.filter(user=request.user, is_default=True).update(
        is_default=False
    )
    address.is_default = True
    address.save(update_fields=["is_default"])
    messages.success(request, f"'{address.label}' set as your default address.")
    return redirect("profile_settings")


@login_required
@require_POST
def delete_saved_address(request, pk):
    if not is_buyer_mode(request):
        return HttpResponseForbidden("Switch to Buyer Mode to manage addresses.")

    address = get_object_or_404(SavedAddress, pk=pk, user=request.user)
    was_default = address.is_default
    label = address.label
    address.delete()
    if was_default:
        nxt = SavedAddress.objects.filter(user=request.user).first()
        if nxt:
            nxt.is_default = True
            nxt.save(update_fields=["is_default"])
    messages.info(request, f"Removed address '{label}'.")
    return redirect("profile_settings")


@login_required
@require_POST
def switch_mode(request):

    if request.user.role != User.Role.ARTISAN:
        return HttpResponseForbidden(
            "Only artisans can switch between Buyer and Seller modes."
        )

    requested_mode = request.POST.get("mode", "").upper()
    current_mode = get_active_mode(request)

    if requested_mode in (SELLER_MODE, BUYER_MODE):
        new_mode = requested_mode
    else:
        new_mode = BUYER_MODE if current_mode == SELLER_MODE else SELLER_MODE

    request.session["active_mode"] = new_mode

    if new_mode == BUYER_MODE:
        messages.info(
            request,
            "Switched to Buyer Mode. You can now browse and buy from other artisans.",
        )
        return redirect("product_list")

    messages.info(request, "Switched to Seller Mode.")
    return redirect("dashboard")


def user_logout(request):

    if request.method == "POST":
        logout(request)

    return redirect("home")
