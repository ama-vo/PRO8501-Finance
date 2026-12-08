import re
from decimal import Decimal

import yfinance as yf
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import close_old_connections
from django.utils import timezone

from .models import PriceAlert, format_price

SYMBOL_PATTERN = re.compile(r"[A-Z0-9.^=\-]{1,20}")
WORKER_CHANNEL = "price-worker"


def tick_group(symbol):
    return "ticks_" + symbol.replace("^", "_I_").replace("=", "_E_")


# Channels allows only letters and underscore, but Yahoo's ticker  has '=' and '^' in their name


def to_price(value):
    try:
        price = Decimal(f"{float(value):.7g}")
    except (TypeError, ValueError):
        return None
    if price.is_finite() and price > 0:
        return price
    return None


def active_symbols():
    close_old_connections()
    return set(
        PriceAlert.objects.filter(status=PriceAlert.Status.ACTIVE).values_list(
            "symbol", flat=True
        )
    )


def current_price(symbol):
    try:
        return to_price(yf.Ticker(symbol).fast_info["last_price"])
    except Exception:
        return None


def check_price(symbol, price):
    close_old_connections()
    alerts = PriceAlert.objects.filter(symbol=symbol, status=PriceAlert.Status.ACTIVE)

    for alert in alerts:
        if alert.is_reached_by(price):
            trigger_alert(alert, price)


def trigger_alert(alert, price):
    async_to_sync(get_channel_layer().group_send)(
        f"user_{alert.user_id}",
        {
            "type": "alert.triggered",
            "payload": {
                "type": "alert.triggered",
                "symbol": alert.symbol,
                "direction": alert.direction,
                "target": format_price(alert.target_price),
                "price": format_price(price),
            },
        },
    )

    alert.status = PriceAlert.Status.PAUSED
    alert.last_triggered_at = timezone.now()
    alert.save(update_fields=["status", "last_triggered_at"])
