import json

from django.db import models
from django.conf import settings


class Category(models.Model):

    name = models.CharField(max_length=100, unique=True)

    description = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Product(models.Model):

    class ProductStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    artisan = models.ForeignKey(
        "artisans.Artisan", on_delete=models.CASCADE, related_name="products"
    )

    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )

    name = models.CharField(max_length=200)

    description = models.TextField()

    materials = models.TextField(blank=True, default="")

    dimensions = models.TextField(blank=True, default="")

    care_notes = models.TextField(blank=True, default="")

    price = models.DecimalField(max_digits=10, decimal_places=2)

    stock_quantity = models.PositiveIntegerField(default=0)

    image = models.ImageField(upload_to="products/", blank=True, null=True)

    status = models.CharField(
        max_length=20, choices=ProductStatus.choices, default=ProductStatus.PENDING
    )

    is_pinned_to_profile = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    @property
    def gallery_images_data(self):
        items = []
        seen = set()
        for pi in self.images.all():
            if pi.image and pi.image.name not in seen:
                seen.add(pi.image.name)
                items.append(
                    {"url": pi.image.url, "is_primary": bool(pi.is_primary)}
                )
        if not items and self.image:
            items.append({"url": self.image.url, "is_primary": True})
        return items

    @property
    def gallery_json(self):
        return json.dumps(self.gallery_images_data)


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="products/")
    is_primary = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "position", "created_at"]

    def __str__(self):
        role = "Primary" if self.is_primary else f"#{self.position + 1}"
        return f"{self.product.name} ({role})"
