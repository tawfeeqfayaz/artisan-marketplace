from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_POST, require_http_methods
from django.db import transaction

from .models import Cart, CartItem, Order, OrderItem
from .forms import CheckoutForm

from products.models import Product


def customer_only(request):
    """Allow shopping cart operations only for customer accounts."""
    if request.user.role != "CUSTOMER":
        return False
    return True


@login_required
def cart_detail(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can access the shopping cart.")

    cart, created = Cart.objects.get_or_create(user=request.user)

    cart_items = cart.items.select_related("product", "product__category").all()

    context = {
        "cart": cart,
        "cart_items": cart_items,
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

    if product.stock_quantity < 1:
        messages.error(request, "This product is currently out of stock.")
        return redirect("product_detail", pk=product.id)

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (ValueError, TypeError):
        quantity = 1

    if quantity < 1:
        messages.error(request, "Please select a valid quantity.")
        return redirect("product_detail", pk=product.id)

    with transaction.atomic():

        cart, created = Cart.objects.get_or_create(user=request.user)

        cart_item = CartItem.objects.filter(cart=cart, product=product).first()

        current_quantity = cart_item.quantity if cart_item else 0

        if current_quantity + quantity > product.stock_quantity:

            messages.error(
                request, f"Only {product.stock_quantity} units are available."
            )

            return redirect("product_detail", pk=product.id)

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

    product_name = cart_item.product.name

    cart_item.delete()

    messages.success(request, f"{product_name} removed from your cart.")

    return redirect("cart_detail")


@login_required
@require_http_methods(["GET", "POST"])
def checkout(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can place orders.")

    cart = get_object_or_404(Cart, user=request.user)

    cart_items = list(cart.items.select_related("product").all())

    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect("cart_detail")

    if request.method == "POST":

        form = CheckoutForm(request.POST)

        if form.is_valid():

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

                messages.error(request, str(error))
                return redirect("cart_detail")

            messages.success(
                request, f"Your order #{order.id} has been placed successfully."
            )

            return redirect("order_history")

    else:

        form = CheckoutForm()

    context = {
        "form": form,
        "cart": cart,
        "cart_items": cart_items,
    }

    return render(request, "orders/checkout.html", context)


@login_required
def order_history(request):

    if not customer_only(request):
        return HttpResponseForbidden("Only customers can view customer order history.")

    orders = (
        Order.objects.filter(customer=request.user)
        .prefetch_related("items")
        .order_by("-created_at")
    )

    return render(request, "orders/order_history.html", {"orders": orders})


@login_required
def artisan_orders(request):

    if request.user.role != "ARTISAN":
        return HttpResponseForbidden("Only artisans can access this page.")

    order_items = (
        OrderItem.objects.filter(product__artisan__user=request.user)
        .select_related("order", "product", "order__customer")
        .order_by("-order__created_at")
    )

    context = {
        "order_items": order_items,
    }

    return render(request, "orders/artisan_orders.html", context)


@login_required
@require_POST
def update_order_item_status(request, item_id):

    if request.user.role != "ARTISAN":
        return HttpResponseForbidden("Only artisans can update order status.")

    order_item = get_object_or_404(
        OrderItem, id=item_id, product__artisan__user=request.user
    )

    new_status = request.POST.get("status")

    allowed_statuses = [
        OrderItem.ItemStatus.PROCESSING,
        OrderItem.ItemStatus.SHIPPED,
        OrderItem.ItemStatus.DELIVERED,
    ]

    if new_status not in allowed_statuses:
        messages.error(request, "Invalid order status.")
        return redirect("artisan_orders")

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
        return redirect("artisan_orders")

    order_item.item_status = new_status
    order_item.save(update_fields=["item_status"])

    messages.success(
        request, f"Status updated to {order_item.get_item_status_display()}."
    )

    return redirect("artisan_orders")
