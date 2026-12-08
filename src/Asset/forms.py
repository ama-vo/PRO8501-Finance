from django import forms

from .models import (
    Asset,
    CurrentAccount,
    Furniture,
    PrivateEquity,
    RealEstate,
    SavingAccount,
    Security,
    TaxWrapper,
)

asset_common_field = ["name", "Opendate", "devise", "value"]


class AssetForm(forms.ModelForm):
    class Meta:
        model = Asset
        fields = asset_common_field


class SearchUserAssetForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user and "taxwrapper_link" in self.fields:
            self.fields["taxwrapper_link"].queryset = TaxWrapper.objects.filter(
                user=user, Closedate__isnull=True
            )


class CurrentAccountForm(SearchUserAssetForm):
    class Meta:
        model = CurrentAccount
        fields = asset_common_field + ["interest_rate"]


class SavingAccountForm(SearchUserAssetForm):
    class Meta:
        model = SavingAccount
        fields = asset_common_field + ["is_regulate", "ceilling", "gross_rate"]


class TaxWrapperForm(SearchUserAssetForm):
    class Meta:
        model = TaxWrapper
        fields = ["name", "Opendate", "devise", "cash_balance", "tax_wrapper_type"]


class SecurityForm(SearchUserAssetForm):
    class Meta:
        model = Security
        fields = asset_common_field + [
            "ticker_code",
            "security_type",
            "taxwrapper_link",
        ]


class PrivateEquityForm(SearchUserAssetForm):
    class Meta:
        model = PrivateEquity
        fields = asset_common_field + ["codeLEI", "numberFundUnit"]


class FurnitureForm(SearchUserAssetForm):
    class Meta:
        model = Furniture
        fields = asset_common_field + ["address", "sellingPrice"]


class RealEstateForm(SearchUserAssetForm):
    class Meta:
        model = RealEstate
        fields = asset_common_field + ["address", "sellingPrice"]
