from django import forms

from . import services
from .models import PriceAlert


class PriceAlertForm(forms.ModelForm):
    current_price = None

    class Meta:
        model = PriceAlert
        fields = ["symbol", "direction", "target_price"]
        widgets = {
            "symbol": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ticker (e.g. AAPL, AIR.PA, BTC-USD)",
                    "autocomplete": "off",
                }
            ),
            "direction": forms.Select(attrs={"class": "form-select"}),
            "target_price": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Target price",
                    "step": "any",
                }
            ),
        }

    def clean_symbol(self):
        symbol = self.cleaned_data["symbol"].strip().upper()
        if not services.SYMBOL_PATTERN.fullmatch(symbol):
            raise forms.ValidationError("Invalid ticker.")

        self.current_price = services.current_price(symbol)
        if self.current_price is None:
            raise forms.ValidationError("Ticker not found.")
        return symbol
