from django.contrib import admin

from .models import PriceAlert


@admin.register(PriceAlert)
class PriceAlertAdmin(admin.ModelAdmin):
    list_display = (
        "symbol",
        "direction",
        "target_price",
        "status",
        "user",
        "last_triggered_at",
    )
    list_filter = ("status", "direction")
    search_fields = ("symbol", "user__username")
