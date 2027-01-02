from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_POST, require_http_methods
from django.db import transaction
from django.utils.http import url_has_allowed_host_and_scheme

from .models import Cart, CartItem, Order, OrderItem, Wishlist, WishlistItem
from .forms import CheckoutForm

from decimal import Decimal

from accounts.modes import is_buyer_mode, is_seller_mode
from accounts.models import SavedAddress
from products.models import Product


def customer_only(request):
    """Allow shopping cart and wishlist operations only in Buyer Mode."""
    return is_buyer_mode(request)


def _add_product_to_wishlist(user, product):
    """Add a product to the user's wishlist if it is not already present."""
    wishlist, _ = Wishlist.objects.get_or_create(user=user)
    _, created = WishlistItem.objects.get_or_create(wishlist=wishlist, product=product)
    return created


def _move_out_of_stock_items_to_wishlist(user, cart):
    """Move any out-of-stock cart items to the user's wishlist and return their names."""
    out_of_stock_items = list(
        cart.items.select_related("product").filter(product__stock_quantity__lt=1)
    )
    if not out_of_stock_items:
        return []

    moved_names = []
    with transaction.atomic():
        wishlist, _ = Wishlist.objects.get_or_create(user=user)
        for item in out_of_stock_items:
            WishlistItem.objects.get_or_create(wishlist=wishlist, product=item.product)
            moved_names.append(item.product.name)
            item.delete()
    return moved_names


def _safe_next_redirect(request, fallback_url):
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return fallback_url


@login_required
def cart_detail(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can access the shopping cart.")

    cart, created = Cart.objects.get_or_create(user=request.user)

    moved_names = _move_out_of_stock_items_to_wishlist(request.user, cart)
    if moved_names:
        items_label = ", ".join(moved_names)
        messages.warning(
            request,
            f"Out-of-stock item(s) moved to your wishlist: {items_label}.",
        )

    cart_items = list(
        cart.items.select_related(
            "product",
            "product__category",
            "product__artisan",
            "product__artisan__user",
        ).order_by("product__artisan_id", "id")
    )

    studio_map = {}
    studio_groups = []
    for item in cart_items:
        artisan = item.product.artisan
        if artisan.id not in studio_map:
            shop_words = [w for w in artisan.display_shop_name.split() if w]
            initials = "".join(w[0] for w in shop_words[:2]).upper() or "CR"
            group = {
                "artisan": artisan,
                "initials": initials,
                "items": [],
                "subtotal": Decimal("0"),
            }
            studio_map[artisan.id] = group
            studio_groups.append(group)
        studio_map[artisan.id]["items"].append(item)
        studio_map[artisan.id]["subtotal"] += item.subtotal

    default_address = (
        SavedAddress.objects.filter(user=request.user)
        .order_by("-is_default", "-created_at")
        .first()
    )

    context = {
        "cart": cart,
        "cart_items": cart_items,
        "studio_groups": studio_groups,
        "studio_count": len(studio_groups),
        "default_address": default_address,
    }

    return render(request, "orders/cart_detail.html", context)


@login_required
@require_POST
def add_to_cart(request, product_id):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can add products to the cart.")

    product = get_object_or_404(
        Product,
        id=product_id,
        status="APPROVED",
        artisan__verification_status="APPROVED",
    )

    if product.artisan.user_id == request.user.id:
        messages.error(request, "You cannot purchase your own product.")
        return _safe_next_redirect(request, redirect("product_detail", pk=product.id))

    if product.stock_quantity < 1:
        added = _add_product_to_wishlist(request.user, product)
        if added:
            messages.warning(
                request,
                f"{product.name} is currently out of stock and has been added to your wishlist.",
            )
        else:
            messages.info(
                request,
                f"{product.name} is currently out of stock (already in your wishlist).",
            )
        return _safe_next_redirect(request, redirect("product_detail", pk=product.id))

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (ValueError, TypeError):
        quantity = 1

    if quantity < 1:
        messages.error(request, "Please select a valid quantity.")
        return _safe_next_redirect(request, redirect("product_detail", pk=product.id))

    with transaction.atomic():

        cart, created = Cart.objects.get_or_create(user=request.user)

        cart_item = CartItem.objects.filter(cart=cart, product=product).first()

        current_quantity = cart_item.quantity if cart_item else 0

        if current_quantity + quantity > product.stock_quantity:

            messages.error(
                request, f"Only {product.stock_quantity} units are available."
            )

            return _safe_next_redirect(
                request, redirect("product_detail", pk=product.id)
            )

        if cart_item:
            cart_item.quantity += quantity
            cart_item.save(update_fields=["quantity"])
        else:
            CartItem.objects.create(cart=cart, product=product, quantity=quantity)

    messages.success(request, f"{product.name} added to your cart.")

    return redirect("cart_detail")


@login_required
@require_POST
def update_cart_item(request, item_id):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can update cart items.")

    cart = get_object_or_404(Cart, user=request.user)

    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)

    if cart_item.product.stock_quantity < 1:
        product_name = cart_item.product.name
        with transaction.atomic():
            _add_product_to_wishlist(request.user, cart_item.product)
            cart_item.delete()
        messages.warning(
            request,
            f"{product_name} is now out of stock and has been moved to your wishlist.",
        )
        return redirect("cart_detail")

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (ValueError, TypeError):
        messages.error(request, "Invalid quantity.")
        return redirect("cart_detail")

    if quantity < 1:
        messages.error(request, "Quantity must be at least 1.")
        return redirect("cart_detail")

    if quantity > cart_item.product.stock_quantity:
        messages.error(
            request, f"Only {cart_item.product.stock_quantity} units are available."
        )
        return redirect("cart_detail")

    cart_item.quantity = quantity
    cart_item.save(update_fields=["quantity"])

    messages.success(request, "Cart updated successfully.")

    return redirect("cart_detail")


@login_required
@require_POST
def remove_cart_item(request, item_id):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can remove cart items.")

    cart = get_object_or_404(Cart, user=request.user)

    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)

    product = cart_item.product
    product_name = product.name

    with transaction.atomic():
        added = _add_product_to_wishlist(request.user, product)
        cart_item.delete()

    if added:
        messages.info(
            request,
            f"{product_name} was removed from your cart and moved to your wishlist.",
        )
    else:
        messages.info(
            request,
            f"{product_name} was removed from your cart (already in your wishlist).",
        )

    return redirect("cart_detail")


@login_required
def wishlist_detail(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can access the wishlist.")

    from accounts.views import _collector_sidebar_context

    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)

    wishlist_items = list(
        wishlist.items.select_related(
            "product", "product__category", "product__artisan", "product__artisan__user"
        ).prefetch_related("product__images").order_by("-created_at")
    )

    in_stock_count = sum(1 for i in wishlist_items if i.product.stock_quantity > 0)

    context = _collector_sidebar_context(request.user)
    context.update(
        {
            "wishlist": wishlist,
            "wishlist_items": wishlist_items,
            "in_stock_count": in_stock_count,
            "wishlisted_product_ids": {i.product_id for i in wishlist_items},
            "collector_active_tab": "wishlist",
        }
    )

    return render(request, "orders/wishlist.html", context)


@login_required
@require_POST
def add_to_wishlist(request, product_id):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can add products to the wishlist.")

    product = get_object_or_404(
        Product,
        id=product_id,
        status="APPROVED",
        artisan__verification_status="APPROVED",
    )

    added = _add_product_to_wishlist(request.user, product)

    if added:
        messages.success(request, f"{product.name} added to your wishlist.")
    else:
        messages.info(request, f"{product.name} is already in your wishlist.")

    return _safe_next_redirect(request, redirect("product_detail", pk=product.id))


@login_required
@require_POST
def remove_from_wishlist(request, item_id):

    if not customer_only(request):
        return HttpResponseForbidden(
            "Only customers can remove products from the wishlist."
        )

    wishlist = get_object_or_404(Wishlist, user=request.user)

    wishlist_item = get_object_or_404(WishlistItem, id=item_id, wishlist=wishlist)

    product_name = wishlist_item.product.name
    wishlist_item.delete()

    messages.success(request, f"{product_name} removed from your wishlist.")

    return redirect("wishlist_detail")


@login_required
@require_POST
def move_to_cart(request, item_id):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can move items to the cart.")

    wishlist = get_object_or_404(Wishlist, user=request.user)

    wishlist_item = get_object_or_404(
        WishlistItem.objects.select_related("product", "product__artisan"),
        id=item_id,
        wishlist=wishlist,
    )

    product = wishlist_item.product

    if product.status != "APPROVED" or product.artisan.verification_status != "APPROVED":
        messages.error(request, f"{product.name} is no longer available.")
        return redirect("wishlist_detail")

    if product.stock_quantity < 1:
        messages.warning(
            request,
            f"{product.name} is still out of stock and remains in your wishlist.",
        )
        return redirect("wishlist_detail")

    with transaction.atomic():
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart_item = CartItem.objects.filter(cart=cart, product=product).first()
        current_quantity = cart_item.quantity if cart_item else 0

        if current_quantity + 1 > product.stock_quantity:
            messages.error(
                request, f"Only {product.stock_quantity} units are available."
            )
            return redirect("wishlist_detail")

        if cart_item:
            cart_item.quantity += 1
            cart_item.save(update_fields=["quantity"])
        else:
            CartItem.objects.create(cart=cart, product=product, quantity=1)

        wishlist_item.delete()

    messages.success(request, f"{product.name} moved to your cart.")

    return redirect("cart_detail")


@login_required
@require_POST
def move_all_to_cart(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can move items to the cart.")

    wishlist = get_object_or_404(Wishlist, user=request.user)
    items = list(
        wishlist.items.select_related("product", "product__artisan")
    )
    if not items:
        messages.info(request, "Your wishlist is empty.")
        return redirect("wishlist_detail")

    moved = 0
    skipped = 0
    with transaction.atomic():
        cart, _ = Cart.objects.get_or_create(user=request.user)
        for wi in items:
            product = wi.product
            if (
                product.status != "APPROVED"
                or product.artisan.verification_status != "APPROVED"
                or product.stock_quantity < 1
                or product.artisan.user_id == request.user.id
            ):
                skipped += 1
                continue
            cart_item = CartItem.objects.filter(cart=cart, product=product).first()
            current_qty = cart_item.quantity if cart_item else 0
            if current_qty + 1 > product.stock_quantity:
                skipped += 1
                continue
            if cart_item:
                cart_item.quantity += 1
                cart_item.save(update_fields=["quantity"])
            else:
                CartItem.objects.create(cart=cart, product=product, quantity=1)
            wi.delete()
            moved += 1

    if moved:
        msg = f"Moved {moved} item{'s' if moved != 1 else ''} to your shopping bag."
        if skipped:
            msg += f" ({skipped} skipped — out of stock or unavailable.)"
        messages.success(request, msg)
        return redirect("cart_detail")

    messages.warning(request, "No in-stock items could be moved to your bag.")
    return redirect("wishlist_detail")


@login_required
@require_http_methods(["GET", "POST"])
def checkout(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can place orders.")

    cart = get_object_or_404(Cart, user=request.user)

    moved_names = _move_out_of_stock_items_to_wishlist(request.user, cart)
    if moved_names:
        items_label = ", ".join(moved_names)
        messages.warning(
            request,
            f"Out-of-stock item(s) moved to your wishlist: {items_label}.",
        )

    cart_items = list(
        cart.items.select_related(
            "product",
            "product__category",
            "product__artisan",
            "product__artisan__user",
        ).order_by("product__artisan_id", "id")
    )

    if not cart_items:
        if not moved_names:
            messages.error(request, "Your cart is empty.")
        return redirect("cart_detail")

    saved_addresses = list(
        SavedAddress.objects.filter(user=request.user).order_by(
            "-is_default", "-created_at"
        )
    )
    default_address = saved_addresses[0] if saved_addresses else None
    studio_count = len({item.product.artisan_id for item in cart_items})

    if request.method == "POST":

        form = CheckoutForm(request.POST)

        if form.is_valid():

            out_of_stock_item_ids = []

            try:
                with transaction.atomic():

                    # Lock the cart to prevent simultaneous checkout.
                    locked_cart = Cart.objects.select_for_update().get(pk=cart.pk)

                    locked_items = list(locked_cart.items.all())

                    if not locked_items:
                        messages.error(request, "Your cart is empty.")
                        return redirect("cart_detail")

                    product_ids = [item.product_id for item in locked_items]

                    # Lock products before checking and reducing stock.
                    locked_products = {
                        product.id: product
                        for product in Product.objects.select_for_update().filter(
                            id__in=product_ids
                        )
                    }

                    total_amount = 0
                    order_items_data = []

                    for item in locked_items:

                        product = locked_products.get(item.product_id)

                        if product is None:
                            raise ValueError(
                                "A product in your cart is no longer available."
                            )

                        if (
                            product.status != "APPROVED"
                            or product.artisan.verification_status != "APPROVED"
                        ):
                            raise ValueError(f"{product.name} is no longer available.")

                        if product.stock_quantity < 1:
                            out_of_stock_item_ids.append(item.id)
                            continue

                        if item.quantity > product.stock_quantity:
                            raise ValueError(
                                f"Insufficient stock for {product.name}. "
                                f"Available quantity: {product.stock_quantity}."
                            )

                        subtotal = product.price * item.quantity
                        total_amount += subtotal

                        order_items_data.append(
                            {
                                "product": product,
                                "product_name": product.name,
                                "price": product.price,
                                "quantity": item.quantity,
                            }
                        )

                    if out_of_stock_item_ids:
                        raise ValueError("OUT_OF_STOCK_ITEMS")

                    # Create the order.
                    order = Order.objects.create(
                        customer=request.user,
                        full_name=form.cleaned_data["full_name"],
                        phone_number=form.cleaned_data["phone_number"],
                        address=form.cleaned_data["address"],
                        city=form.cleaned_data["city"],
                        state=form.cleaned_data["state"],
                        postal_code=form.cleaned_data["postal_code"],
                        total_amount=total_amount,
                        order_status=Order.OrderStatus.PENDING,
                        payment_status=Order.PaymentStatus.PENDING,
                    )

                    # Create order items and reduce stock.
                    for item_data in order_items_data:

                        OrderItem.objects.create(order=order, **item_data)

                        product = item_data["product"]
                        product.stock_quantity -= item_data["quantity"]
                        product.save(update_fields=["stock_quantity"])

                    # Empty the cart after successful order creation.
                    locked_cart.items.all().delete()

            except ValueError as error:

                if out_of_stock_item_ids:
                    moved_after_lock = []
                    with transaction.atomic():
                        oos_items = list(
                            cart.items.select_related("product").filter(
                                id__in=out_of_stock_item_ids
                            )
                        )
                        wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
                        for oos_item in oos_items:
                            WishlistItem.objects.get_or_create(
                                wishlist=wishlist, product=oos_item.product
                            )
                            moved_after_lock.append(oos_item.product.name)
                            oos_item.delete()
                    items_label = ", ".join(moved_after_lock)
                    messages.warning(
                        request,
                        f"Out-of-stock item(s) moved to your wishlist: {items_label}.",
                    )
                    return redirect("cart_detail")

                messages.error(request, str(error))
                return redirect("cart_detail")

            messages.success(
                request, f"Your order #{order.id} has been placed successfully."
            )

            return redirect("order_confirmation", order_id=order.id)

    else:
        initial = {}
        if default_address:
            initial = {
                "full_name": default_address.full_name,
                "phone_number": default_address.phone_number or request.user.phone_number,
                "address": default_address.street,
                "city": default_address.city,
                "state": default_address.state,
                "postal_code": default_address.postal_code,
            }
        else:
            full_name = request.user.get_full_name().strip()
            if full_name:
                initial["full_name"] = full_name
            if request.user.phone_number:
                initial["phone_number"] = request.user.phone_number

        form = CheckoutForm(initial=initial)

    context = {
        "form": form,
        "cart": cart,
        "cart_items": cart_items,
        "saved_addresses": saved_addresses,
        "default_address": default_address,
        "studio_count": studio_count,
    }

    return render(request, "orders/checkout.html", context)


@login_required
def order_confirmation(request, order_id):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can view order confirmations.")

    order = get_object_or_404(
        Order.objects.prefetch_related(
            "items",
            "items__product",
            "items__product__artisan",
            "items__product__artisan__user",
        ),
        pk=order_id,
        customer=request.user,
    )
    items = list(order.items.all())
    piece_count = sum(i.quantity for i in items)
    studio_count = len(
        {i.product.artisan_id for i in items if i.product_id}
    )

    return render(
        request,
        "orders/order_confirmation.html",
        {
            "order": order,
            "items": items,
            "piece_count": piece_count,
            "studio_count": studio_count,
        },
    )


@login_required
def order_history(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can view customer order history.")

    from accounts.views import _collector_sidebar_context

    orders = (
        Order.objects.filter(customer=request.user)
        .prefetch_related("items", "items__product", "items__product__artisan", "items__product__artisan__user")
        .order_by("-created_at")
    )

    context = _collector_sidebar_context(request.user)
    context.update(
        {
            "orders": orders,
            "collector_active_tab": "orders",
        }
    )

    return render(request, "orders/order_history.html", context)


@login_required
def artisan_orders(request):

    if not is_seller_mode(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to access this page."
        )

    order_items = (
        OrderItem.objects.filter(product__artisan__user=request.user)
        .select_related("order", "product", "order__customer")
        .order_by("-order__created_at")
    )

    context = {
        "order_items": order_items,
        "seller_nav_active": "orders",
    }

    return render(request, "orders/artisan_orders.html", context)


@login_required
@require_POST
def update_order_item_status(request, item_id):

    if not is_seller_mode(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to update order status."
        )

    order_item = get_object_or_404(
        OrderItem, id=item_id, product__artisan__user=request.user
    )

    next_page = request.POST.get("next", "artisan_orders")
    target_redirect = "dashboard" if next_page == "dashboard" else "artisan_orders"

    if order_item.product.artisan.verification_status != "APPROVED":
        messages.warning(
            request,
            "Your artisan account is awaiting verification. Order actions are disabled until approved.",
        )
        return redirect(target_redirect)

    new_status = request.POST.get("status")

    allowed_statuses = [
        OrderItem.ItemStatus.PROCESSING,
        OrderItem.ItemStatus.SHIPPED,
        OrderItem.ItemStatus.DELIVERED,
    ]

    if new_status not in allowed_statuses:
        messages.error(request, "Invalid order status.")
        return redirect(target_redirect)

    current_status = order_item.item_status

    # Prevent moving backwards in the fulfilment process.
    status_order = {
        OrderItem.ItemStatus.PENDING: 0,
        OrderItem.ItemStatus.PROCESSING: 1,
        OrderItem.ItemStatus.SHIPPED: 2,
        OrderItem.ItemStatus.DELIVERED: 3,
    }

    if status_order[new_status] != status_order[current_status] + 1:
        messages.error(
            request, "Invalid status transition. Follow the fulfilment sequence."
        )
        return redirect(target_redirect)

    order_item.item_status = new_status
    order_item.save(update_fields=["item_status"])

    messages.success(
        request, f"Status updated to {order_item.get_item_status_display()}."
    )

    return redirect(target_redirect)
