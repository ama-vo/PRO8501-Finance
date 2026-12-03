from django import forms

from . import services
from .models import MAX_ACTIVE_ALERTS, PriceAlert


def count_active_alerts(user):
    return PriceAlert.objects.filter(user=user, status=PriceAlert.Status.ACTIVE).count()


class PriceAlertForm(forms.ModelForm):
    direction = forms.ChoiceField(
        choices=PriceAlert.Direction.choices,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = PriceAlert
        fields = ['symbol', 'direction', 'target_price']
        widgets = {
            'symbol': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ticker (e.g. AAPL, AIR.PA, BTC-USD)',
                'autocomplete': 'off',
            }),
            'target_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Target price',
                'step': 'any',
            }),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.current_price = None

    def clean_symbol(self):
        symbol = self.cleaned_data['symbol'].strip().upper()
        if not services.SYMBOL_PATTERN.fullmatch(symbol):
            raise forms.ValidationError('Invalid ticker (e.g. AAPL, AIR.PA, BTC-USD).')
        self.current_price = services.current_price(symbol)
        if self.current_price is None:
            raise forms.ValidationError('Ticker not found on Yahoo Finance.')
        return symbol

    def clean_target_price(self):
        price = self.cleaned_data['target_price']
        if price <= 0:
            raise forms.ValidationError('The price must be greater than 0.')
        return price

    def clean(self):
        cleaned_data = super().clean()
        if count_active_alerts(self.user) >= MAX_ACTIVE_ALERTS:
            raise forms.ValidationError(
                f'You already have {MAX_ACTIVE_ALERTS} active alerts. '
                'Pause or delete one first.'
            )
        return cleaned_data

    def save(self, commit=True):
        alert = super().save(commit=False)
        alert.user = self.user
        if commit:
            alert.save()
        return alert
