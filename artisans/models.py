from django.db import models
from django.conf import settings


class Artisan(models.Model):

    class VerificationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="artisan_profile",
    )

    location = models.CharField(max_length=150)

    shop_name = models.CharField(max_length=150, blank=True, default="")

    phone_number = models.CharField(max_length=30, blank=True, default="")

    street = models.CharField(max_length=255, blank=True, default="")

    city = models.CharField(max_length=100, blank=True, default="")

    state = models.CharField(max_length=100, blank=True, default="")

    country = models.CharField(max_length=100, blank=True, default="India")

    postal_code = models.CharField(max_length=20, blank=True, default="")

    specialization = models.CharField(max_length=150)

    biography = models.TextField()

    experience = models.PositiveIntegerField(
        default=0, help_text="Years of experience"
    )

    profile_image = models.ImageField(
        upload_to="artisan_profiles/", blank=True, null=True
    )

    banner_image = models.ImageField(
        upload_to="artisan_banners/", blank=True, null=True
    )

    tagline = models.CharField(max_length=200, blank=True, default="")

    craft_tags = models.CharField(
        max_length=300,
        blank=True,
        default="",
        help_text="Comma-separated tags, e.g. Wheel-Thrown, Small-Batch Kiln",
    )

    dispatch_window = models.CharField(
        max_length=80, blank=True, default="3–5 business days"
    )

    studio_visits = models.CharField(
        max_length=120, blank=True, default="By appointment"
    )

    commissions_open = models.BooleanField(default=True)

    order_status_open = models.BooleanField(default=True)

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    @property
    def display_shop_name(self):
        full_name = self.user.get_full_name().strip() or self.user.username
        shop = (self.shop_name or "").strip()
        if (
            not shop
            or shop.lower() == full_name.lower()
            or shop.lower() == self.user.username.lower()
        ):
            return f"{full_name}'s Studio"
        return shop

    @property
    def tag_list(self):
        return [t.strip() for t in (self.craft_tags or "").split(",") if t.strip()]

    @property
    def full_address(self):
        parts = [
            (self.street or "").strip(),
            (self.city or "").strip(),
            " ".join(
                p for p in [(self.state or "").strip(), (self.postal_code or "").strip()] if p
            ),
            (self.country or "").strip(),
        ]
        joined = ", ".join(p for p in parts if p)
        return joined or self.location

    @property
    def profile_strength(self):
        checks = [
            bool((self.shop_name or "").strip()),
            bool((self.specialization or "").strip()),
            bool((self.biography or "").strip()),
            bool(self.profile_image),
            bool(self.banner_image),
            bool((self.tagline or "").strip()),
            bool((self.craft_tags or "").strip()),
            bool((self.street or "").strip()),
            bool((self.city or "").strip()),
            bool((self.state or "").strip()),
            bool((self.postal_code or "").strip()),
        ]
        return int(round((sum(checks) / len(checks)) * 100))

    def __str__(self):
        return f"{self.user.username} - {self.specialization}"


class ArtisanMessage(models.Model):
    artisan = models.ForeignKey(
        Artisan, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="artisan_messages_sent",
    )
    subject = models.CharField(max_length=150, blank=True, default="")
    body = models.TextField()
    reply_text = models.TextField(blank=True, default="")
    replied_at = models.DateTimeField(blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sender.username} -> {self.artisan.display_shop_name}"


class ArtisanFollow(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="followed_artisans",
    )
    artisan = models.ForeignKey(
        Artisan, on_delete=models.CASCADE, related_name="followers"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "artisan"], name="unique_follow_per_artisan"
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} follows {self.artisan.display_shop_name}"
