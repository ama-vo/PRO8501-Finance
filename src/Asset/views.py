import financedatabase as fd
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from Asset.forms import (
    AssetForm,
    CurrentAccountForm,
    FurnitureForm,
    PrivateEquityForm,
    RealEstateForm,
    SavingAccountForm,
    SecurityForm,
    TaxWrapperForm,
)
from market.services import get_history
from transaction.signals import record_asset_closed

from .functions import get_ticker, search_tickers
from .models import Asset, CurrentAccount, Security, TaxWrapper, record_asset_snapshot

ASSET_FORMS = {
    "Ca": CurrentAccountForm,
    "Sa": SavingAccountForm,
    "Tw": TaxWrapperForm,
    "Sc": SecurityForm,
    "Pe": PrivateEquityForm,
    "Pp": FurnitureForm,
    "Re": RealEstateForm,
}


def _asset_description_queryset(user):
    """Load asset cards and tax-wrapper positions without per-row queries."""
    active_securities = Security.objects.filter(Closedate__isnull=True)
    return (
        Asset.objects.filter(user=user)
        .select_related("taxwrapper")
        .prefetch_related(
            Prefetch(
                "taxwrapper__security",
                queryset=active_securities,
                to_attr="active_security_list",
            )
        )
    )


templates_map = {
    "Ca": "asset_type_attributs/current_account.html",
    "Sa": "asset_type_attributs/saving_account.html",
    "Tw": "asset_type_attributs/tax_wrapper.html",
    "Sc": "asset_type_attributs/security.html",
    "Pe": "asset_type_attributs/private_equity.html",
    "Cry": "asset_type_attributs/cryptocurrency.html",
    "Pp": "asset_type_attributs/furniture.html",
    "Re": "asset_type_attributs/real_estate.html",
}


def build_asset_context(request):

    assets = _asset_description_queryset(request.user)

    total_asset_value = 0
    for asset_item in assets:
        if asset_item.type != "Stocks":
            total_asset_value += asset_item.value

    asset_percentage = {}
    if total_asset_value > 0:
        for asset_item in assets:
            if asset_item.type != "Stocks":
                key = str(asset_item.type).replace(" ", "_")
                percentage = (asset_item.value / total_asset_value) * 100
                asset_percentage[key] = round(
                    asset_percentage.get(key, 0) + percentage, 1
                )

    return {
        "assets": assets,
        "asset_types": Asset.Asset_Type,
        "currency": Asset.Devise.choices,
        "total_asset_value": total_asset_value,
        "asset_percentages": asset_percentage,
        "common_fields": AssetForm(),
    }


@login_required
def homePageAsset(request):

    if request.headers.get("HX-Request") and request.method == "GET":
        asset_type = request.GET.get("asset_type")
        if asset_type == "init":
            return HttpResponse("")

        template_front = templates_map.get(asset_type)
        form_class = ASSET_FORMS.get(asset_type)

        if template_front:
            context = {
                "wrappers": request.user.actif.filter(
                    type="Tax Wrappers", Closedate__isnull=True
                )
            }
            if form_class:
                context["template_name"] = form_class(user=request.user)
            return render(request, template_front, context)

    if request.method == "POST":

        asset_type = request.POST.get("asset_type")

        form_class = ASSET_FORMS.get(asset_type)

        if form_class:

            form_info = form_class(request.POST, user=request.user)

            if form_info.is_valid():

                asset = form_info.save(commit=False)
                asset.user = request.user
                asset.save()

                if request.headers.get("HX-Request"):

                    assets = _asset_description_queryset(request.user)
                    return render(request, "assetDescription.html", {"assets": assets})
            else:
                print(form_info.errors)

        return render(request, "asset_homepage.html", build_asset_context(request))

    return render(request, "asset_homepage.html", build_asset_context(request))


@login_required
def tickerSearch(request):

    security_type = request.GET.get("security_type")
    print(security_type)
    search = request.GET.get("ticker_code", "").strip()

    if security_type != "ETF" and security_type != "SS" and security_type != "CRY":
        return HttpResponse(
            '<div class="text-secondary small">No catalogue for bonds. Enter the ticker by hand.</div>'
        )

    if len(search) < 2:
        return HttpResponse(
            '<div class="text-secondary small">Type at least 2 characters.</div>'
        )

    tickers = search_tickers(security_type, search)
    return render(request, "stocksSearch/ticker_results.html", {"tickers": tickers})


@login_required
@require_POST
def closeAsset(request, asset_id):
    with transaction.atomic():
        closed_at = timezone.now()
        closed_date = timezone.localdate()
        asset = get_object_or_404(
            Asset.objects.select_for_update(),
            id=asset_id,
            user=request.user,
            Closedate__isnull=True,
        )
        closed_assets = [asset.pk]
        wrapper_id = None

        if asset.type == Asset.Asset_Type.TW:
            closed_assets.extend(
                Security.objects.filter(
                    taxwrapper_link_id=asset.pk,
                    Closedate__isnull=True,
                ).values_list("pk", flat=True)
            )
            TaxWrapper.objects.filter(pk=asset.pk).update(cash_balance=0)
        elif asset.type == Asset.Asset_Type.SC:
            wrapper_id = (
                Security.objects.filter(pk=asset.pk)
                .values_list(
                    "taxwrapper_link_id",
                    flat=True,
                )
                .first()
            )

        previous_values = dict(
            Asset.objects.filter(pk__in=closed_assets).values_list("pk", "value")
        )

        Asset.objects.filter(
            pk__in=closed_assets,
            user=request.user,
            Closedate__isnull=True,
        ).update(Closedate=closed_date, value=0)

        for closed_asset in Asset.objects.filter(pk__in=closed_assets):
            record_asset_snapshot(closed_asset, captured_at=closed_at)
            record_asset_closed(
                closed_asset, previous_values.get(closed_asset.pk, 0), closed_date
            )

        if asset.type == Asset.Asset_Type.TW:
            TaxWrapper.objects.get(pk=asset.pk).save(update_fields=["value"])
        elif wrapper_id is not None:
            TaxWrapper.objects.get(pk=wrapper_id).save(update_fields=["value"])

    assets = _asset_description_queryset(request.user)
    return render(request, "assetDescription.html", {"assets": assets})


@login_required
def deleteAsset(request, asset_id):

    if request.method == "POST":
        asset = get_object_or_404(Asset, id=asset_id, user=request.user)
        asset.delete()

    assets = _asset_description_queryset(request.user)
    return render(request, "assetDescription.html", {"assets": assets})


@login_required
def modifyAsset(request, asset_id):

    asset = get_object_or_404(
        Asset,
        id=asset_id,
        user=request.user,
        Closedate__isnull=True,
    )

    form_class = ASSET_FORMS.get(asset.get_type_display())
    assets = _asset_description_queryset(request.user)
    asset_type_model = get_object_or_404(
        form_class._meta.model, id=asset_id, user=request.user
    )

    if request.method == "POST":

        form = form_class(request.POST, instance=asset_type_model, user=request.user)

        if form.is_valid():
            form.save()
        else:
            print(form.errors)

        assets = _asset_description_queryset(request.user)
        return render(request, "assetDescription.html", {"assets": assets})

    form = form_class(instance=asset_type_model, user=request.user)
    context = {
        "common_fields": form,
        "template_name": form,
        "assets": assets,
        "asset": asset,
        "attributs_template": templates_map.get(asset.get_type_display()),
    }
    return render(request, "modalFormContent.html", context)


@login_required
def getAsset(request, asset_id):

    security = get_object_or_404(
        Security.objects.select_related("taxwrapper_link"),
        id=asset_id,
        user=request.user,
        Closedate__isnull=True,
    )

    history = get_history(
        security.ticker_code,
        start=security.Opendate,
    )

    context = {
        "security": security,
        "history": history,
        "prices": [],
        "last_close": None,
        "dates": [],
        "last_date": None,
        "current_value": None,
        "gain": None,
        "actual_values": [],
        "chart_value": {
            "labels": [],
            "values": [],
            "invested": security.value,
        },
        "ticker_info": None,
        "buy_price": None,
        "wrapper_share": None,
        "history_unavailable": not bool(history),
    }

    if history:
        ticker_info = get_ticker(
            security.security_type,
            security.ticker_code,
        )

        prices = history["values"]
        dates = history["labels"]

        last_close = prices[-1]
        last_date = dates[-1]

        current_value = round(
            last_close * security.shares_count,
            2,
        )

        gain = round(
            current_value - security.value,
            2,
        )

        actual_values = [
            round(price * security.shares_count, 2)
            for price in prices
        ]

        chart_value = {
            "labels": dates,
            "values": actual_values,
            "invested": security.value,
        }

        context.update({
            "prices": prices,
            "last_close": last_close,
            "dates": dates,
            "last_date": last_date,
            "current_value": current_value,
            "gain": gain,
            "actual_values": actual_values,
            "chart_value": chart_value,
            "ticker_info": ticker_info,
        })

        if security.shares_count:
            context["buy_price"] = round(
                security.value / security.shares_count,
                2,
            )

        wrapper_value = security.taxwrapper_link.value

        if wrapper_value:
            context["wrapper_share"] = round(
                security.value / wrapper_value * 100,
                1,
            )

    return render(request, "getAsset.html", context)
