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

    specialization = models.CharField(max_length=150)

    biography = models.TextField()

    experience = models.PositiveIntegerField(help_text="Years of experience")

    profile_image = models.ImageField(
        upload_to="artisan_profiles/", blank=True, null=True
    )

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.specialization}"
