from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import ProtectedError, Sum
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.modes import is_buyer_mode, is_seller_mode
from orders.models import OrderItem, WishlistItem
from products.models import Category, Product, ProductImage

from .models import Artisan, ArtisanFollow, ArtisanMessage

MAX_PRODUCT_IMAGES = 6


def _resolve_category(category_id, custom_category=""):
    if category_id == "__other__":
        name = (custom_category or "").strip()[:100] or "Other"
        existing = Category.objects.filter(name__iexact=name).first()
        return existing or Category.objects.create(name=name)
    return get_object_or_404(Category, id=category_id)


def get_studio_camera_roll(artisan, limit=6):
    """Return up to `limit` unique images previously uploaded by this artisan."""
    if not artisan:
        return []
    items = []
    seen = set()

    def _add(field):
        if field and field.name and field.name not in seen and len(items) < limit:
            seen.add(field.name)
            filename = field.name.rsplit("/", 1)[-1]
            items.append({"url": field.url, "name": filename, "path": field.name})

    for img in (
        ProductImage.objects.filter(product__artisan=artisan)
        .order_by("-created_at")[:18]
    ):
        _add(img.image)
        if len(items) >= limit:
            return items

    for prod in (
        Product.objects.filter(artisan=artisan)
        .exclude(image="")
        .order_by("-created_at")[:18]
    ):
        _add(prod.image)
        if len(items) >= limit:
            return items

    _add(artisan.banner_image)
    _add(artisan.profile_image)
    return items


def _require_seller(request):
    if not request.user.is_authenticated:
        return False
    if request.user.role != "ARTISAN":
        return False
    if not is_seller_mode(request):
        return False
    return True


def _is_approved_artisan(artisan):
    return artisan is not None and artisan.verification_status == Artisan.VerificationStatus.APPROVED


def _block_unverified_artisan(request, artisan):
    if artisan.verification_status == Artisan.VerificationStatus.PENDING:
        messages.warning(
            request,
            "Your artisan account is awaiting verification. Listing and inventory actions are disabled until approved.",
        )
    else:
        messages.error(
            request,
            "Your artisan account is not approved. Listing and inventory actions are disabled.",
        )
    return redirect("dashboard")


def _get_artisan(user):
    return get_object_or_404(Artisan, user=user)


@login_required
def artisan_listings(request):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to manage listings."
        )

    artisan = _get_artisan(request.user)
    categories = Category.objects.all().order_by("name")
    products = (
        Product.objects.filter(artisan=artisan)
        .select_related("category")
        .order_by("-created_at")
    )

    context = {
        "artisan": artisan,
        "categories": categories,
        "products": products,
        "studio_camera_roll": get_studio_camera_roll(artisan),
        "seller_nav_active": "listings",
    }
    return render(request, "artisans/listings.html", context)


@login_required
@require_POST
def artisan_listing_create(request):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to create listings."
        )

    artisan = _get_artisan(request.user)
    if not _is_approved_artisan(artisan):
        return _block_unverified_artisan(request, artisan)

    name = (request.POST.get("name") or "").strip()
    category_id = request.POST.get("category")
    price_raw = (request.POST.get("price") or "").strip()
    stock_raw = (request.POST.get("stock_quantity") or "0").strip()
    visibility = (request.POST.get("visibility") or "active").strip().lower()
    materials = (request.POST.get("materials") or "").strip()
    dimensions = (request.POST.get("dimensions") or "").strip()
    care_notes = (request.POST.get("care_notes") or "").strip()
    raw_description = (request.POST.get("description") or "").strip()

    if raw_description:
        description = raw_description
    else:
        desc_parts = [p for p in [materials, care_notes] if p]
        if dimensions:
            desc_parts.append(f"Dimensions: {dimensions}")
        description = " — ".join(desc_parts) if desc_parts else name

    uploaded_images = request.FILES.getlist("images")
    if not uploaded_images and request.FILES.get("image"):
        uploaded_images = [request.FILES.get("image")]
    uploaded_images = uploaded_images[:MAX_PRODUCT_IMAGES]

    try:
        primary_index = int(request.POST.get("primary_index", "0"))
    except (ValueError, TypeError):
        primary_index = 0
    if uploaded_images and not (0 <= primary_index < len(uploaded_images)):
        primary_index = 0

    if not name or not category_id or not price_raw:
        messages.error(request, "Please fill in all required product fields.")
        return redirect("artisan_listings")

    if len(name) > 80:
        messages.error(request, "Piece title must be 80 characters or fewer.")
        return redirect("artisan_listings")

    if len(care_notes) > 300:
        messages.error(
            request, "Product description must be 300 characters or fewer."
        )
        return redirect("artisan_listings")

    try:
        price = Decimal(price_raw)
        if price < 0:
            raise ValueError("negative")
    except Exception:
        messages.error(request, "Please enter a valid price.")
        return redirect("artisan_listings")

    try:
        stock_quantity = max(0, int(stock_raw))
    except ValueError:
        stock_quantity = 0

    status = (
        Product.ProductStatus.DRAFT
        if visibility == "draft"
        else Product.ProductStatus.PENDING
    )

    category = _resolve_category(
        category_id, request.POST.get("custom_category", "")
    )
    primary_file = uploaded_images[primary_index] if uploaded_images else None

    product = Product.objects.create(
        artisan=artisan,
        category=category,
        name=name,
        description=description,
        materials=materials,
        dimensions=dimensions,
        care_notes=care_notes,
        price=price,
        stock_quantity=stock_quantity,
        image=primary_file,
        status=status,
    )

    for idx, img_file in enumerate(uploaded_images):
        is_primary = idx == primary_index
        if is_primary and product.image:
            ProductImage.objects.create(
                product=product,
                image=product.image,
                is_primary=True,
                position=idx,
            )
        else:
            ProductImage.objects.create(
                product=product,
                image=img_file,
                is_primary=is_primary,
                position=idx,
            )

    if status == Product.ProductStatus.DRAFT:
        messages.success(
            request,
            f"{name} has been saved as a draft in your listings.",
        )
    else:
        messages.success(
            request,
            f"{name} has been submitted for review and added to your listings.",
        )
    return redirect("artisan_listings")


@login_required
def artisan_listing_edit(request, pk):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to edit listings."
        )

    artisan = _get_artisan(request.user)
    if not _is_approved_artisan(artisan):
        return _block_unverified_artisan(request, artisan)

    product = get_object_or_404(Product, pk=pk, artisan=artisan)
    categories = Category.objects.all().order_by("name")

    # Backfill ProductImage for legacy single-image listings so the gallery editor stays consistent
    if product.image and not product.images.exists():
        ProductImage.objects.create(
            product=product,
            image=product.image,
            is_primary=True,
            position=0,
        )

    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        category_id = request.POST.get("category")
        price_raw = (request.POST.get("price") or "").strip()
        stock_raw = (request.POST.get("stock_quantity") or "0").strip()
        visibility = (request.POST.get("visibility") or "active").strip().lower()
        materials = (request.POST.get("materials") or "").strip()
        dimensions = (request.POST.get("dimensions") or "").strip()
        care_notes = (request.POST.get("care_notes") or "").strip()
        raw_description = (request.POST.get("description") or "").strip()

        if not name or not category_id or not price_raw:
            messages.error(request, "Please fill in all required fields.")
        elif len(name) > 80:
            messages.error(request, "Piece title must be 80 characters or fewer.")
        elif len(care_notes) > 300:
            messages.error(
                request, "Product description must be 300 characters or fewer."
            )
        else:
            try:
                price = Decimal(price_raw)
                if price < 0:
                    raise ValueError("negative")
                stock_quantity = max(0, int(stock_raw))

                if raw_description:
                    description = raw_description
                else:
                    desc_parts = [p for p in [materials, care_notes] if p]
                    if dimensions:
                        desc_parts.append(f"Dimensions: {dimensions}")
                    description = " — ".join(desc_parts) if desc_parts else name

                product.category = _resolve_category(
                    category_id, request.POST.get("custom_category", "")
                )
                product.name = name
                product.description = description
                product.materials = materials
                product.dimensions = dimensions
                product.care_notes = care_notes
                product.price = price
                product.stock_quantity = stock_quantity

                if visibility == "draft":
                    product.status = Product.ProductStatus.DRAFT
                    product.is_pinned_to_profile = False
                elif product.status == Product.ProductStatus.DRAFT:
                    product.status = Product.ProductStatus.PENDING

                # Manage existing photos removal
                remove_ids = set()
                for rid in request.POST.getlist("remove_image_ids"):
                    try:
                        remove_ids.add(int(rid))
                    except ValueError:
                        pass
                if remove_ids:
                    ProductImage.objects.filter(
                        product=product, id__in=remove_ids
                    ).delete()

                # Append new uploaded photos up to MAX_PRODUCT_IMAGES total
                remaining_qs = list(
                    ProductImage.objects.filter(product=product).order_by(
                        "-is_primary", "position", "created_at"
                    )
                )
                slots_left = max(0, MAX_PRODUCT_IMAGES - len(remaining_qs))
                new_files = request.FILES.getlist("new_images")
                if not new_files and request.FILES.get("image"):
                    new_files = [request.FILES.get("image")]
                new_files = new_files[:slots_left]

                created_new = []
                base_pos = len(remaining_qs)
                for offset, img_file in enumerate(new_files):
                    created_new.append(
                        ProductImage.objects.create(
                            product=product,
                            image=img_file,
                            is_primary=False,
                            position=base_pos + offset,
                        )
                    )

                # Determine primary cover
                all_imgs = list(
                    ProductImage.objects.filter(product=product).order_by(
                        "position", "created_at"
                    )
                )
                primary_target = None
                primary_new_idx = request.POST.get("primary_new_index", "").strip()
                primary_existing_id = request.POST.get(
                    "primary_existing_id", ""
                ).strip()

                if primary_new_idx.isdigit():
                    nidx = int(primary_new_idx)
                    if 0 <= nidx < len(created_new):
                        primary_target = created_new[nidx]
                elif primary_existing_id.isdigit():
                    eid = int(primary_existing_id)
                    primary_target = next(
                        (pi for pi in all_imgs if pi.id == eid), None
                    )

                if not primary_target and all_imgs:
                    primary_target = next(
                        (pi for pi in all_imgs if pi.is_primary), all_imgs[0]
                    )

                if primary_target:
                    ProductImage.objects.filter(product=product).update(
                        is_primary=False
                    )
                    primary_target.is_primary = True
                    primary_target.save(update_fields=["is_primary"])
                    product.image = primary_target.image
                else:
                    product.image = None

                # Re-index positions sequentially
                for idx, pi in enumerate(
                    ProductImage.objects.filter(product=product).order_by(
                        "-is_primary", "position", "created_at"
                    )
                ):
                    if pi.position != idx:
                        pi.position = idx
                        pi.save(update_fields=["position"])

                product.save()
                messages.success(request, f"{product.name} updated successfully.")
                return redirect("artisan_listings")
            except Exception:
                messages.error(request, "Please enter valid price and stock values.")

    existing_images = list(
        ProductImage.objects.filter(product=product).order_by(
            "-is_primary", "position", "created_at"
        )
    )
    return render(
        request,
        "artisans/listing_edit.html",
        {
            "product": product,
            "categories": categories,
            "existing_images": existing_images,
            "max_product_images": MAX_PRODUCT_IMAGES,
            "seller_nav_active": "listings",
        },
    )


@login_required
@require_POST
def artisan_listing_stock(request, pk):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to update stock."
        )

    artisan = _get_artisan(request.user)
    if not _is_approved_artisan(artisan):
        return _block_unverified_artisan(request, artisan)

    product = get_object_or_404(Product, pk=pk, artisan=artisan)
    try:
        delta = int(request.POST.get("delta", 0))
    except ValueError:
        delta = 0

    new_stock = max(0, product.stock_quantity + delta)
    product.stock_quantity = new_stock
    product.save(update_fields=["stock_quantity"])

    if delta > 0:
        messages.success(
            request, f"Restocked {product.name}. Current stock: {new_stock}."
        )
    else:
        messages.info(
            request, f"Updated stock for {product.name} to {new_stock}."
        )

    next_target = request.POST.get("next", "artisan_listings")
    if next_target == "dashboard":
        return redirect("dashboard")
    return redirect("artisan_listings")


@login_required
@require_POST
def artisan_listing_delete(request, pk):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to remove listings."
        )

    artisan = _get_artisan(request.user)
    if not _is_approved_artisan(artisan):
        return _block_unverified_artisan(request, artisan)

    product = get_object_or_404(Product, pk=pk, artisan=artisan)
    name = product.name
    try:
        product.delete()
        messages.success(request, f"{name} was removed from your listings.")
    except ProtectedError:
        messages.error(
            request,
            f"Cannot delete {name} because it is linked to existing orders.",
        )
    return redirect("artisan_listings")


@login_required
def artisan_earnings(request):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to view earnings."
        )

    artisan = _get_artisan(request.user)
    items = list(
        OrderItem.objects.filter(product__artisan=artisan)
        .select_related("order", "product")
        .order_by("-order__created_at")
    )

    creator_share = Decimal("0.88")
    delivered_gross = Decimal("0.00")
    pending_gross = Decimal("0.00")
    delivered_items = []

    for item in items:
        item_total = item.price * item.quantity
        if item.item_status == OrderItem.ItemStatus.DELIVERED:
            delivered_gross += item_total
            item.creator_amount = (item_total * creator_share).quantize(Decimal("1"))
            delivered_items.append(item)
        else:
            pending_gross += item_total

    available_amount = (delivered_gross * creator_share).quantize(Decimal("1"))
    pending_amount = (pending_gross * creator_share).quantize(Decimal("1"))
    lifetime_amount = ((delivered_gross + pending_gross) * creator_share).quantize(
        Decimal("1")
    )

    context = {
        "artisan": artisan,
        "available_amount": available_amount,
        "pending_amount": pending_amount,
        "lifetime_amount": lifetime_amount,
        "delivered_items": delivered_items,
        "seller_nav_active": "earnings",
    }
    return render(request, "artisans/earnings.html", context)


MAX_PROFILE_LISTINGS = 6


@login_required
def artisan_profile(request):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to view your studio profile."
        )

    artisan = _get_artisan(request.user)
    approved_products = list(
        Product.objects.filter(
            artisan=artisan,
            status=Product.ProductStatus.APPROVED,
        )
        .select_related("category")
        .order_by("-is_pinned_to_profile", "-created_at")
    )
    pinned_products = [p for p in approved_products if p.is_pinned_to_profile]
    unpinned_products = [p for p in approved_products if not p.is_pinned_to_profile]

    context = {
        "artisan": artisan,
        "approved_products": approved_products,
        "pinned_products": pinned_products,
        "unpinned_products": unpinned_products,
        "pinned_count": len(pinned_products),
        "max_profile_listings": MAX_PROFILE_LISTINGS,
        "seller_nav_active": "profile",
    }
    return render(request, "artisans/studio_profile.html", context)


@login_required
@require_POST
def artisan_profile_toggle_listing(request, pk):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to manage profile listings."
        )

    artisan = _get_artisan(request.user)
    if not _is_approved_artisan(artisan):
        return _block_unverified_artisan(request, artisan)

    product = get_object_or_404(Product, pk=pk, artisan=artisan)

    if product.status != Product.ProductStatus.APPROVED:
        messages.warning(
            request,
            "Only active approved listings can be pinned to your studio profile.",
        )
        return redirect("artisan_profile")

    if product.is_pinned_to_profile:
        product.is_pinned_to_profile = False
        product.save(update_fields=["is_pinned_to_profile"])
        messages.info(request, f"Unpinned {product.name} from your studio profile.")
        return redirect("artisan_profile")

    current_pinned = Product.objects.filter(
        artisan=artisan,
        status=Product.ProductStatus.APPROVED,
        is_pinned_to_profile=True,
    ).count()

    if current_pinned >= MAX_PROFILE_LISTINGS:
        messages.warning(
            request,
            f"You can only pin up to {MAX_PROFILE_LISTINGS} active approved listings to your profile.",
        )
        return redirect("artisan_profile")

    product.is_pinned_to_profile = True
    product.save(update_fields=["is_pinned_to_profile"])
    messages.success(request, f"Pinned {product.name} to your studio profile.")
    return redirect("artisan_profile")


@login_required
@require_POST
def artisan_profile_edit(request):
    if not _require_seller(request):
        return HttpResponseForbidden(
            "Switch to Seller Mode as an artisan to edit your studio profile."
        )

    artisan = _get_artisan(request.user)
    if not _is_approved_artisan(artisan):
        return _block_unverified_artisan(request, artisan)

    section = request.POST.get("section", "story")
    if section == "story":
        full_name = request.user.get_full_name().strip() or request.user.username
        raw_shop = (request.POST.get("shop_name") or "").strip()
        if raw_shop:
            artisan.shop_name = (
                f"{full_name}'s Studio"
                if raw_shop.lower() == full_name.lower()
                else raw_shop
            )
        specialization = (request.POST.get("specialization") or "").strip()
        if specialization:
            artisan.specialization = specialization
        artisan.tagline = (request.POST.get("tagline") or "").strip()
        biography = (request.POST.get("biography") or "").strip()
        if biography:
            artisan.biography = biography
        artisan.craft_tags = (request.POST.get("craft_tags") or "").strip()
        if request.FILES.get("profile_image"):
            artisan.profile_image = request.FILES["profile_image"]
        if request.FILES.get("banner_image"):
            artisan.banner_image = request.FILES["banner_image"]
        artisan.save()
        messages.success(request, "Studio profile updated successfully.")
    elif section == "settings":
        artisan.street = (request.POST.get("street") or "").strip()
        artisan.city = (request.POST.get("city") or "").strip()
        artisan.state = (request.POST.get("state") or "").strip()
        artisan.country = (request.POST.get("country") or "India").strip() or "India"
        artisan.postal_code = (request.POST.get("postal_code") or "").strip()
        if artisan.city:
            suffix = "IN" if artisan.country.lower() == "india" else artisan.country
            artisan.location = f"{artisan.city}, {suffix}"
        artisan.dispatch_window = (
            request.POST.get("dispatch_window") or "3–5 business days"
        ).strip()
        artisan.studio_visits = (
            request.POST.get("studio_visits") or "By appointment"
        ).strip()
        artisan.commissions_open = request.POST.get("commissions_open") == "on"
        artisan.order_status_open = request.POST.get("order_status_open") == "on"
        artisan.save()
        messages.success(request, "Studio address and settings updated.")

    return redirect("artisan_profile")


def artisan_public_profile(request, pk):
    """Public buyer-facing studio profile showing up to 6 seller-pinned approved listings."""
    artisan = get_object_or_404(
        Artisan.objects.select_related("user"),
        pk=pk,
    )

    is_owner = request.user.is_authenticated and request.user.id == artisan.user_id
    if artisan.verification_status != Artisan.VerificationStatus.APPROVED and not is_owner:
        return get_object_or_404(
            Artisan.objects.select_related("user"),
            pk=pk,
            verification_status=Artisan.VerificationStatus.APPROVED,
        )

    pinned_products = list(
        Product.objects.filter(
            artisan=artisan,
            status=Product.ProductStatus.APPROVED,
            is_pinned_to_profile=True,
        )
        .select_related("category", "artisan", "artisan__user")
        .prefetch_related("images")
        .order_by("-created_at")[:MAX_PROFILE_LISTINGS]
    )

    wishlisted_product_ids = set()
    if is_buyer_mode(request):
        wishlisted_product_ids = set(
            WishlistItem.objects.filter(
                wishlist__user=request.user,
                product_id__in=[p.id for p in pinned_products],
            ).values_list("product_id", flat=True)
        )

    delivered_pieces_count = (
        OrderItem.objects.filter(
            product__artisan=artisan,
            item_status=OrderItem.ItemStatus.DELIVERED,
        ).aggregate(total=Sum("quantity"))["total"]
        or 0
    )

    is_following = False
    if is_buyer_mode(request):
        is_following = ArtisanFollow.objects.filter(
            user=request.user, artisan=artisan
        ).exists()

    context = {
        "artisan": artisan,
        "pinned_products": pinned_products,
        "wishlisted_product_ids": wishlisted_product_ids,
        "delivered_pieces_count": delivered_pieces_count,
        "is_following": is_following,
        "is_owner_preview": is_owner and is_seller_mode(request),
    }
    return render(request, "artisans/public_profile.html", context)


@login_required
@require_POST
def artisan_toggle_follow(request, pk):
    """Toggle following an approved artisan studio for Buyer Mode users."""
    if not is_buyer_mode(request):
        return HttpResponseForbidden("Switch to Buyer Mode to follow studios.")

    artisan = get_object_or_404(
        Artisan, pk=pk, verification_status=Artisan.VerificationStatus.APPROVED
    )
    if artisan.user_id == request.user.id:
        messages.error(request, "You cannot follow your own studio.")
        return redirect("artisan_public_profile", pk=artisan.id)

    follow = ArtisanFollow.objects.filter(user=request.user, artisan=artisan).first()
    if follow:
        follow.delete()
        messages.info(request, f"Unfollowed {artisan.display_shop_name}.")
    else:
        ArtisanFollow.objects.create(user=request.user, artisan=artisan)
        messages.success(request, f"Now following {artisan.display_shop_name}.")

    if request.POST.get("next") == "following":
        return redirect("followed_artisans")
    return redirect("artisan_public_profile", pk=artisan.id)


@login_required
@require_POST
def artisan_send_message(request, pk):
    """Allow signed-in buyers to send a message to an approved artisan studio."""
    if not is_buyer_mode(request):
        return HttpResponseForbidden("Switch to Buyer Mode to message artisans.")

    artisan = get_object_or_404(
        Artisan, pk=pk, verification_status=Artisan.VerificationStatus.APPROVED
    )
    if artisan.user_id == request.user.id:
        messages.error(request, "You cannot message your own studio.")
        return redirect("artisan_public_profile", pk=artisan.id)

    subject = (request.POST.get("subject") or "").strip()
    body = (request.POST.get("body") or "").strip()
    if not body:
        messages.error(request, "Please write a message before sending.")
        return redirect("artisan_public_profile", pk=artisan.id)

    ArtisanMessage.objects.create(
        artisan=artisan,
        sender=request.user,
        subject=subject or "Studio Inquiry",
        body=body,
    )
    messages.success(request, f"Your message was sent to {artisan.display_shop_name}.")
    return redirect("artisan_public_profile", pk=artisan.id)


@login_required
@require_POST
def artisan_message_reply(request, pk):
    """Allow an artisan in Seller Mode to reply to a buyer message."""
    if not _require_seller(request):
        return HttpResponseForbidden("Switch to Seller Mode to reply to messages.")

    artisan = _get_artisan(request.user)
    if not _is_approved_artisan(artisan):
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse(
                {"ok": False, "error": "Available after admin verification."},
                status=403,
            )
        return _block_unverified_artisan(request, artisan)

    msg = get_object_or_404(ArtisanMessage, pk=pk, artisan=artisan)
    reply_text = (request.POST.get("reply_text") or "").strip()
    if not reply_text:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse(
                {"ok": False, "error": "Please write a reply."}, status=400
            )
        messages.error(request, "Please write a reply before sending.")
        return redirect("dashboard")

    msg.reply_text = reply_text
    msg.replied_at = timezone.now()
    msg.is_read = True
    msg.save(update_fields=["reply_text", "replied_at", "is_read"])

    unread_count = ArtisanMessage.objects.filter(
        artisan=artisan, is_read=False
    ).count()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse(
            {
                "ok": True,
                "reply_text": msg.reply_text,
                "replied_at": timezone.localtime(msg.replied_at).strftime(
                    "%b %d, %Y %I:%M %p"
                ),
                "unread_count": unread_count,
            }
        )

    messages.success(request, "Reply sent successfully.")
    return redirect("dashboard")


@login_required
@require_POST
def artisan_message_read(request, pk):
    """Mark an artisan inbox message as read."""
    if not _require_seller(request):
        return JsonResponse({"ok": False}, status=403)

    artisan = _get_artisan(request.user)
    msg = get_object_or_404(ArtisanMessage, pk=pk, artisan=artisan)
    if not msg.is_read:
        msg.is_read = True
        msg.save(update_fields=["is_read"])
    unread_count = ArtisanMessage.objects.filter(
        artisan=artisan, is_read=False
    ).count()
    return JsonResponse({"ok": True, "unread_count": unread_count})
