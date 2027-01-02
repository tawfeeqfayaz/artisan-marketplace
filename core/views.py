from django.http import Http404
from django.shortcuts import render, redirect

from accounts.modes import is_buyer_mode, is_seller_mode
from artisans.models import Artisan
from orders.models import WishlistItem
from products.models import Category, Product


INFO_PAGES = {
    "about": {
        "eyebrow": "OUR COMPANY",
        "title": "About Craftopia",
        "subtitle": "Connecting discerning collectors directly with verified independent artisans across India.",
        "sections": [
            {
                "heading": "Why We Built Craftopia",
                "body": "Craftopia celebrates slow craft and human hands. Every studio on the marketplace is reviewed by our curatorial team so buyers know their purchase supports genuine handmade work, not mass production.",
            },
            {
                "heading": "Direct-to-Studio Economics",
                "body": "88% of every sale goes directly to the artisan studio. Artisans manage their own catalog, small-batch inventory, and insured plastic-free packaging from workshop to doorstep.",
            },
            {
                "heading": "For Makers & Collectors",
                "body": "Artisans can switch seamlessly between Seller Mode (to run their studio) and Buyer Mode (to support fellow makers). Collectors can follow studios, save wishlists, and message makers directly.",
            },
        ],
    },
    "contact": {
        "eyebrow": "GET IN TOUCH",
        "title": "Contact Us",
        "subtitle": "Questions about an order, studio application, or custom commission? We're happy to help.",
        "sections": [
            {
                "heading": "Collector & Order Support",
                "body": "Reach our support desk for help with deliveries, damaged parcels, or account access at support@craftopia.example. Include your order number (#) so we can assist you faster.",
            },
            {
                "heading": "Artisan Onboarding",
                "body": "Applying to sell your craft? Studio applications are typically reviewed within 2–3 business days. Email studios@craftopia.example if you need to update your submission.",
            },
            {
                "heading": "Message a Studio Directly",
                "body": "For product-specific questions—custom dimensions, gift notes, or upcoming kiln batches—visit any artisan's public studio profile and use the Message Artisan button.",
            },
        ],
    },
    "faq": {
        "eyebrow": "HELP & SUPPORT",
        "title": "Frequently Asked Questions",
        "subtitle": "Quick answers for buyers and independent makers using Craftopia.",
        "sections": [
            {
                "heading": "How are artisans verified?",
                "body": "Every artisan submits studio details, craft specialization, and location before receiving admin approval. Only approved studios can publish live listings visible to buyers.",
            },
            {
                "heading": "How long does shipping take?",
                "body": "Each piece ships directly from the maker's studio in eco-protective packaging. Typical dispatch windows are 3–5 business days, listed on each studio profile and shopping bag card.",
            },
            {
                "heading": "What happens if a cart item sells out?",
                "body": "Any removed or out-of-stock item is automatically moved to your Wishlist so you never lose track of pieces you love.",
            },
            {
                "heading": "What payment methods are accepted?",
                "body": "Craftopia currently supports Cash on Delivery (COD) at checkout, with additional digital payment methods planned for a future release.",
            },
            {
                "heading": "Can artisans also buy from other makers?",
                "body": "Yes! Approved artisans can switch between Seller Mode and Buyer Mode from their profile menu. Self-purchases are prevented automatically.",
            },
        ],
    },
    "terms": {
        "eyebrow": "LEGAL",
        "title": "Terms & Conditions",
        "subtitle": "Simple guidelines governing accounts, listings, and orders on Craftopia.",
        "sections": [
            {
                "heading": "Marketplace Accounts",
                "body": "You are responsible for keeping your account credentials secure and providing accurate contact and delivery information when placing orders or registering a studio.",
            },
            {
                "heading": "Handmade Provenance",
                "body": "Artisans agree to list only original handcrafted works accurately represented in photography, dimensions, materials, and pricing.",
            },
            {
                "heading": "Orders & Fulfillment",
                "body": "Orders placed through Craftopia are fulfilled directly by the independent studio. Stock is reserved upon order confirmation.",
            },
        ],
    },
    "privacy": {
        "eyebrow": "LEGAL",
        "title": "Privacy Policy",
        "subtitle": "How we collect, use, and protect your personal information.",
        "sections": [
            {
                "heading": "Information We Collect",
                "body": "We collect only the details needed to run the marketplace: your name, email address, saved shipping addresses, order history, wishlist, and messages sent to studios.",
            },
            {
                "heading": "How Your Data Is Used",
                "body": "Shipping details are shared strictly with the artisan fulfilling your order. We do not sell your personal information to third parties.",
            },
            {
                "heading": "Account Control",
                "body": "You can update your profile details, preferred craft categories, email preferences, and saved addresses anytime from Profile & Addresses.",
            },
        ],
    },
    "refunds": {
        "eyebrow": "HELP & SUPPORT",
        "title": "Refund & Return Policy",
        "subtitle": "Protecting both collectors and small-batch independent studios.",
        "sections": [
            {
                "heading": "Damaged in Transit",
                "body": "If your piece arrives damaged, please contact support@craftopia.example within 48 hours of delivery with clear photos of the packaging and item so we can coordinate a replacement or refund with the studio.",
            },
            {
                "heading": "Made-to-Order & Small-Batch Pieces",
                "body": "Because handcrafted items carry subtle natural variations in glaze, grain, or weave, minor differences from studio photos are celebrated hallmarks of handmade work rather than defects.",
            },
            {
                "heading": "Order Cancellations",
                "body": "Contact us or message the studio directly before your order enters packing to request a cancellation.",
            },
        ],
    },
}


def info_page(request, slug):
    page = INFO_PAGES.get(slug)
    if not page:
        raise Http404("Page not found")
    nav_links = [
        ("about", "About Us", "info_about"),
        ("contact", "Contact Us", "info_contact"),
        ("faq", "FAQs", "info_faq"),
        ("terms", "Terms & Conditions", "info_terms"),
        ("privacy", "Privacy Policy", "info_privacy"),
        ("refunds", "Refund Policy", "info_refunds"),
    ]
    return render(
        request,
        "core/info_page.html",
        {
            "page": page,
            "slug": slug,
            "nav_links": nav_links,
        },
    )


def home(request):

    if is_seller_mode(request):
        return redirect("dashboard")

    categories = list(Category.objects.all().order_by("name"))

    products = list(
        Product.objects.filter(
            status="APPROVED", artisan__verification_status="APPROVED"
        )
        .select_related("artisan", "artisan__user", "category")
        .prefetch_related("images")
        .order_by("-created_at")
    )

    wishlisted_product_ids = set()
    if is_buyer_mode(request):
        wishlisted_product_ids = set(
            WishlistItem.objects.filter(
                wishlist__user=request.user,
                product_id__in=[p.id for p in products],
            ).values_list("product_id", flat=True)
        )

    verified_artisans_qs = Artisan.objects.filter(
        verification_status="APPROVED"
    ).select_related("user")

    verified_artisan_count = verified_artisans_qs.count()

    featured_artisans = verified_artisans_qs.order_by("-created_at")[:4]

    context = {
        "categories": categories,
        "products": products,
        "visible_categories": categories[:6],
        "wishlisted_product_ids": wishlisted_product_ids,
        "featured_artisans": featured_artisans,
        "verified_artisan_count": verified_artisan_count,
    }

    return render(request, "home.html", context)
