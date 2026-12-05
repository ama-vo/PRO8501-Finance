from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.contrib.auth.decorators import login_required
from market.services import get_history
import financedatabase as fd

from Asset.forms import CryptocurrencyForm, CurrentAccountForm, FurnitureForm, PrivateEquityForm, RealEstateForm, SavingAccountForm, SecurityForm, TaxWrapperForm
from .models import Asset, CurrentAccount, Security
from .functions import get_ticker, search_tickers


ASSET_FORMS = {
    'Ca': CurrentAccountForm,
    'Sa': SavingAccountForm,
    'Tw': TaxWrapperForm,
    'Sc': SecurityForm,
    'Pe': PrivateEquityForm,
    'Cry': CryptocurrencyForm,
    'Pp': FurnitureForm,
    'Re': RealEstateForm,
}


templates_map = {
            'Ca': 'asset_type_attributs/current_account.html',
            'Sa': 'asset_type_attributs/saving_account.html',
            'Tw': 'asset_type_attributs/tax_wrapper.html',
            'Sc': 'asset_type_attributs/security.html',
            'Pe': 'asset_type_attributs/private_equity.html',
            'Cry': 'asset_type_attributs/cryptocurrency.html',
            'Pp': 'asset_type_attributs/furniture.html',
            'Re': 'asset_type_attributs/real_estate.html',

        }


def build_asset_context(request):

    assets = request.user.actif.all()

    total_asset_value = 0
    for asset_item in assets:
        if asset_item.type != 'Stocks':
            total_asset_value += asset_item.value

    asset_percentage = {}
    if total_asset_value > 0:
        for asset_item in assets:
            if asset_item.type != 'Stocks':
                key = str(asset_item.type).replace(" ", "_")
                percentage = (asset_item.value / total_asset_value) * 100
                asset_percentage[key] = round(asset_percentage.get(key, 0) + percentage, 1)

    return {
        "assets": assets,
        "asset_types": Asset.Asset_Type,
        "currency": Asset.Devise.choices,
        "total_asset_value": total_asset_value,
        "asset_percentages": asset_percentage,
    }


@login_required
def homePageAsset(request):


    if request.headers.get("HX-Request"):
        asset_type = request.GET.get("asset_type")
        print(asset_type)
        if asset_type == "init":
            return HttpResponse("")

        else:
            template_name = templates_map.get(asset_type) 
            if template_name:
                return render(request, template_name, {"wrappers"  : request.user.actif.filter(type='Tax Wrappers'),})

        
    if request.method == "POST":

        asset_type = request.POST.get("asset_type")
        
        form_class = ASSET_FORMS.get(asset_type)
        
        if form_class:
            
            form_info = form_class(request.POST)
            
            if form_info.is_valid():

                asset = form_info.save(commit=False)
                asset.user = request.user
                asset.save()
                
                if request.headers.get("HX-Request"):

                    assets = request.user.actif.all()            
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

    if security_type != "ETF" and security_type != "SS":
        return HttpResponse('<div class="text-secondary small">No catalogue for bonds. Enter the ticker by hand.</div>')

    if len(search) < 2:
        return HttpResponse('<div class="text-secondary small">Type at least 2 characters.</div>')

    tickers = search_tickers(security_type, search)
    return render(request, 'stocksSearch/ticker_results.html', {"tickers": tickers})


@login_required
def deleteAsset(request, asset_id):

    if request.method == "POST":
        asset = get_object_or_404(Asset, id=asset_id, user=request.user)
        asset.delete()

    assets = request.user.actif.all()
    return render(request, "assetDescription.html", {"assets": assets})

@login_required
def getAsset(request,asset_id):

    security = get_object_or_404(Security, id=asset_id, user=request.user)
    history = get_history(security.ticker_code, start=security.Opendate)

    if history:
        
        ticker_info = get_ticker(security.security_type,security.ticker_code)
        
        
        prices = history["values"]
        last_close = prices[-1]
        
        dates = history['labels']
        last_date = dates[-1]
        
        current_value = round(last_close * security.shares_count,2)
        gain = round(current_value - security.value,2)

        actual_values =[]

        for price in prices:

            actual_values.append(round(price*security.shares_count,2))

        chart_value = {
            "labels": dates,
            "values": actual_values,
            "invested": security.value,
        }

        context = {
            "security": security,
            "history": history,
            "prices": prices,
            "last_close": last_close,
            "dates": dates,
            "last_date": last_date,
            "current_value": current_value,
            "gain": gain,
            "actual_values": actual_values,
            "chart_value": chart_value,
            "ticker_info": ticker_info,
        }

        if security.shares_count:
            context["buy_price"] = round(security.value / security.shares_count, 2)

        if security.taxwrapper_link.value:
            context["wrapper_share"] = round(security.value / security.taxwrapper_link.value * 100, 1)

        if security.security_type in ("SS", "ETF"):
            context["company"] = get_ticker(security.security_type, security.ticker_code)
    


    return render(request,"getAsset.html", context)

