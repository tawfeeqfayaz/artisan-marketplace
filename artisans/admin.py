from django.contrib import admin
from .models import Artisan, ArtisanFollow, ArtisanMessage


@admin.register(ArtisanFollow)
class ArtisanFollowAdmin(admin.ModelAdmin):
    list_display = ("user", "artisan", "created_at")
    search_fields = ("user__username", "artisan__shop_name")


@admin.register(ArtisanMessage)
class ArtisanMessageAdmin(admin.ModelAdmin):
    list_display = ("sender", "artisan", "subject", "is_read", "created_at", "replied_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("sender__username", "sender__email", "artisan__shop_name", "subject", "body")
    readonly_fields = ("created_at", "replied_at")


@admin.register(Artisan)
class ArtisanAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "shop_name",
        "location",
        "specialization",
        "phone_number",
        "verification_status",
        "created_at",
    )

    list_filter = (
        "verification_status",
        "specialization",
        "state",
    )

    search_fields = (
        "user__username",
        "user__email",
        "shop_name",
        "location",
        "specialization",
        "phone_number",
    )

    list_editable = ("verification_status",)

    readonly_fields = (
        "created_at",
        "updated_at",
    )
