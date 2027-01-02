from django.db.models import Q, Sum

from accounts.modes import get_active_mode, is_buyer_mode, is_seller_mode
from artisans.models import ArtisanMessage

from .models import CartItem, Order, OrderItem, WishlistItem


def _make_initials(first, last, fallback):
    if first and last:
        return (first[0] + last[0]).upper()
    if first:
        return first[:2].upper()
    parts = (fallback or "U").split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[1][0]).upper()
    return (fallback or "U")[:2].upper()


def customer_nav_counts(request):
    """Provide active mode plus live buyer or seller navbar context."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {
            "active_mode": "BUYER",
            "is_buyer_mode": False,
            "is_seller_mode": False,
        }

    buyer_mode = is_buyer_mode(request)
    seller_mode = is_seller_mode(request)

    context = {
        "active_mode": get_active_mode(request),
        "is_buyer_mode": buyer_mode,
        "is_seller_mode": seller_mode,
    }

    if buyer_mode:
        wishlist_count = WishlistItem.objects.filter(wishlist__user=user).count()
        cart_count = (
            CartItem.objects.filter(cart__user=user).aggregate(total=Sum("quantity"))[
                "total"
            ]
            or 0
        )
        in_transit_count = (
            Order.objects.filter(customer=user)
            .filter(
                Q(order_status=Order.OrderStatus.SHIPPED)
                | Q(items__item_status=OrderItem.ItemStatus.SHIPPED)
            )
            .distinct()
            .count()
        )

        first = (user.first_name or "").strip()
        last = (user.last_name or "").strip()
        initials = _make_initials(first, last, user.username)
        short_name = first or user.username
        full_name = user.get_full_name().strip() or user.username

        context.update(
            {
                "nav_wishlist_count": wishlist_count,
                "nav_cart_count": cart_count,
                "nav_in_transit_count": in_transit_count,
                "nav_user_initials": initials,
                "nav_user_short_name": short_name,
                "nav_user_full_name": full_name,
            }
        )
    elif seller_mode:
        artisan = getattr(user, "artisan_profile", None)
        first = (user.first_name or "").strip()
        last = (user.last_name or "").strip()
        full_name = user.get_full_name().strip() or user.username
        studio_name = artisan.display_shop_name if artisan else full_name
        short_name = (
            first
            if first
            else (studio_name.split()[0] if studio_name else user.username)
        )
        initials = (
            _make_initials("", "", studio_name)
            if artisan and artisan.shop_name
            else _make_initials(first, last, user.username)
        )
        pending_count = OrderItem.objects.filter(
            product__artisan__user=user,
            item_status__in=[
                OrderItem.ItemStatus.PENDING,
                OrderItem.ItemStatus.PROCESSING,
            ],
        ).count()
        inbox_messages = (
            list(
                ArtisanMessage.objects.filter(artisan=artisan)
                .select_related("sender")
                .order_by("-created_at")[:25]
            )
            if artisan
            else []
        )
        unread_messages_count = (
            ArtisanMessage.objects.filter(artisan=artisan, is_read=False).count()
            if artisan
            else 0
        )

        context.update(
            {
                "seller_nav_initials": initials,
                "seller_nav_short_name": short_name,
                "seller_nav_studio": studio_name,
                "seller_nav_full_name": full_name,
                "seller_nav_location": artisan.city or artisan.location if artisan else "",
                "seller_nav_status": (
                    artisan.verification_status if artisan else "PENDING"
                ),
                "seller_pending_orders_count": pending_count,
                "seller_inbox_messages": inbox_messages,
                "seller_unread_messages_count": unread_messages_count,
            }
        )

    return context
