SELLER_MODE = "SELLER"
BUYER_MODE = "BUYER"


def get_active_mode(request):
    """Return the current active mode ('SELLER' or 'BUYER') for the request user."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return BUYER_MODE
    if getattr(user, "role", None) != "ARTISAN":
        return BUYER_MODE
    mode = request.session.get("active_mode", SELLER_MODE)
    return mode if mode in (SELLER_MODE, BUYER_MODE) else SELLER_MODE


def is_buyer_mode(request):
    """True for signed-in customers or artisans currently in Buyer Mode."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return False
    return user.role == "CUSTOMER" or (
        user.role == "ARTISAN" and get_active_mode(request) == BUYER_MODE
    )


def is_seller_mode(request):
    """True for signed-in artisans currently in Seller Mode."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return False
    return user.role == "ARTISAN" and get_active_mode(request) == SELLER_MODE
