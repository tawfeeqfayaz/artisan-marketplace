from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):

    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        ARTISAN = "ARTISAN", "Artisan"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    phone_number = models.CharField(max_length=30, blank=True, default="")
    city_region = models.CharField(max_length=150, blank=True, default="")
    favorite_crafts = models.CharField(max_length=300, blank=True, default="")
    studio_drops_opt_in = models.BooleanField(default=True)

    @property
    def favorite_crafts_list(self):
        return [c.strip() for c in (self.favorite_crafts or "").split(",") if c.strip()]

    def __str__(self):
        return f"{self.username} ({self.role})"


class SavedAddress(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="saved_addresses"
    )
    label = models.CharField(max_length=80, default="Home")
    full_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=30, blank=True, default="")
    street = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        return f"{self.label} - {self.user.username}"
