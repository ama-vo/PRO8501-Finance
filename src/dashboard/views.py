from collections import defaultdict
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from Asset.models import Asset, AssetSnapshot


@login_required(login_url="login")
def dashboard(request):
    currency_labels = dict(Asset.Devise.choices)
    asset_type_labels = {
        Asset.Asset_Type.CA: "Current account",
        Asset.Asset_Type.SA: "Savings account",
        Asset.Asset_Type.TW: "Tax wrapper",
        Asset.Asset_Type.SC: "Stock",
        Asset.Asset_Type.PE: "Private equity",
        Asset.Asset_Type.CRY: "Cryptocurrency",
        Asset.Asset_Type.PP: "Personal property",
        Asset.Asset_Type.RE: "Real estate",
    }

    allocation_rows = (
        Asset.objects.filter(user=request.user, Closedate__isnull=True)
        .exclude(type=Asset.Asset_Type.SC)
        .values("devise", "type")
        .annotate(total=Sum("value"))
        .order_by("devise", "type")
    )
    allocations_by_currency = {}
    for row in allocation_rows:
        total = float(row["total"] or 0)
        if total <= 0:
            continue
        currency = row["devise"]
        allocation = allocations_by_currency.setdefault(
            currency,
            {"currency": currency_labels.get(currency, currency), "labels": [], "values": []},
        )
        allocation["labels"].append(asset_type_labels.get(row["type"], row["type"]))
        allocation["values"].append(total)

    snapshots = (
        AssetSnapshot.objects.filter(asset__user=request.user)
        .exclude(asset__type=Asset.Asset_Type.SC)
        .select_related("asset")
        .order_by("date", "pk")
    )
    latest_values = {}
    totals_by_currency = defaultdict(Decimal)
    history_points = []
    for snapshot in snapshots:
        previous = latest_values.get(snapshot.asset_id)
        if previous is not None:
            totals_by_currency[previous[0]] -= previous[1]

        currency = snapshot.asset.devise
        latest_values[snapshot.asset_id] = (currency, snapshot.value)
        totals_by_currency[currency] += snapshot.value
        point = {
            "date": snapshot.date,
            "totals": dict(totals_by_currency),
        }
        if history_points and history_points[-1]["date"] == snapshot.date:
            history_points[-1] = point
        else:
            history_points.append(point)

    history_currencies = sorted(
        {
            currency
            for point in history_points
            for currency in point["totals"]
        }
    )
    history_chart_data = {
        "timestamps": [
            int(point["date"].timestamp() * 1000)
            for point in history_points
        ],
        "time_zone": timezone.get_current_timezone_name(),
        "datasets": [
            {
                "label": currency_labels.get(currency, currency),
                "data": [
                    float(point["totals"].get(currency, 0))
                    for point in history_points
                ],
            }
            for currency in history_currencies
        ],
    }

    allocation_chart_data = [
        {
            "id": f"allocation-chart-{index}",
            **allocation,
        }
        for index, allocation in enumerate(allocations_by_currency.values())
    ]

    return render(
        request,
        "dashboard/dashboard.html",
        {
            "history_chart_data": history_chart_data,
            "has_history": bool(history_points),
            "allocation_chart_data": allocation_chart_data,
            "has_allocations": bool(allocation_chart_data),
        },
    )
