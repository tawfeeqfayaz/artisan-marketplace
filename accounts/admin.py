from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import SavedAddress, User


@admin.register(SavedAddress)
class SavedAddressAdmin(admin.ModelAdmin):
    list_display = ("label", "user", "city", "state", "is_default", "created_at")
    list_filter = ("is_default", "state")
    search_fields = ("user__username", "label", "full_name", "city")


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    fieldsets = UserAdmin.fieldsets + (
        (
            "Marketplace Information",
            {
                "fields": (
                    "role",
                    "phone_number",
                    "city_region",
                    "favorite_crafts",
                    "studio_drops_opt_in",
                ),
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Marketplace Information",
            {
                "fields": ("role",),
            },
        ),
    )
