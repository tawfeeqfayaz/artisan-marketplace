from django.contrib import admin
from .models import Artisan


@admin.register(Artisan)
class ArtisanAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "location",
        "specialization",
        "experience",
        "verification_status",
        "created_at",
    )

    list_filter = (
        "verification_status",
        "specialization",
        "location",
    )

    search_fields = (
        "user__username",
        "user__email",
        "location",
        "specialization",
    )

    list_editable = ("verification_status",)

    readonly_fields = (
        "created_at",
        "updated_at",
    )
