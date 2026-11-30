from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.contrib.auth.decorators import login_required

import financedatabase as fd

from Asset.forms import CryptocurrencyForm, CurrentAccountForm, FurnitureForm, PrivateEquityForm, RealEstateForm, SavingAccountForm, SecurityForm, TaxWrapperForm
from .models import Asset, CurrentAccount
from .functions import search_tickers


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

        assets = request.user.actif.all()
        asset_percentage = {}
        total_asset_value = 0
        for asset_item in assets:
                total_asset_value+=asset_item.value
        
        for asset_item in assets:
            key = str(asset_item.type).replace(" ","_")
            percentage = (asset_item.value / total_asset_value) * 100
            asset_percentage[key] = round(asset_percentage.get(key, 0) + percentage,1)
        print(asset_percentage)
        asset_types = Asset.Asset_Type
        currency = Asset.Devise.choices     
        context = {
                    "assets" : assets,
                    "asset_types" : asset_types,
                    "currency" : currency,
                    "total_asset_value" : total_asset_value,
                    "asset_percentages" : asset_percentage,
                }
        return render(request,"asset_homepage.html", context)
    
    assets = request.user.actif.all()
    asset_percentage = {}
    total_asset_value = 0
    for asset_item in assets:
            total_asset_value+=asset_item.value
    
    for asset_item in assets:
        key = str(asset_item.type).replace(" ","_")
        percentage = (asset_item.value / total_asset_value) * 100
        asset_percentage[key] = round(asset_percentage.get(key, 0) + percentage,1)
    print(asset_percentage)
    asset_types = Asset.Asset_Type
    currency = Asset.Devise.choices     
    context = {
                        "assets" : assets,
                        "asset_types" : asset_types,
                        "currency" : currency,
                        "total_asset_value" : total_asset_value,
                        "asset_percentages" : asset_percentage,
                    }
    return render(request,"asset_homepage.html", context)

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
                 