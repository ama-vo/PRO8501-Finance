from decimal import Decimal

from django.conf import settings
from django.db import models


def format_price(value):
    return format(Decimal(value).normalize(), "f")


class PriceAlert(models.Model):
    class Direction(models.TextChoices):
        ABOVE = "above", "Above"
        BELOW = "below", "Below"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="price_alerts",
    )
    symbol = models.CharField(max_length=20)
    direction = models.CharField(max_length=5, choices=Direction.choices)
    target_price = models.DecimalField(max_digits=18, decimal_places=6)
    status = models.CharField(
        max_length=6, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    last_triggered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "symbol"])]

    @property
    def target_display(self):
        return format_price(self.target_price)

    def is_reached_by(self, price):
        if self.direction == self.Direction.ABOVE:
            return price >= self.target_price
        return price <= self.target_price

    def __str__(self):
        return f"{self.symbol} {self.get_direction_display()} {format_price(self.target_price)}"
