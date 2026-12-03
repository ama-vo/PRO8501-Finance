from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.urls import reverse

from Asset.models import Asset

from .models import Transaction, TransactionCategories


class AssetChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, asset):
        name = getattr(asset, "name", None)
        if name:
            return f"{name} ({asset.get_type_display()})"
        return f"{asset.get_type_display()} (#{asset.pk})"


class TransactionEntryForm(forms.Form):
    amount = forms.DecimalField(
        label="Amount",
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "step": "0.01", "min": "0.01"}
        ),
    )
    category_type = forms.ChoiceField(
        label="Category type",
        required=False,
        choices=(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    specific_name = forms.ChoiceField(
        label="Specific name",
        required=False,
        choices=(("", "Select a specific name"),),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, user, prefix, **kwargs):
        super().__init__(*args, prefix=prefix, **kwargs)
        self.user = user
        categories = TransactionCategories.objects.filter(idutilisateur=user)
        category_types = (
            categories.order_by("type")
            .values_list("type", flat=True)
            .distinct()
        )
        self.fields["category_type"].choices = [
            ("", "Select a category type"),
            *((category_type, category_type) for category_type in category_types),
        ]
        self.fields["category_type"].widget.attrs.update(
            {
                "hx-get": reverse("create"),
                "hx-trigger": "change",
                "hx-target": f"#{self['specific_name'].id_for_label}",
                "hx-select": f"#{self['specific_name'].id_for_label}",
                "hx-swap": "outerHTML",
            }
        )

        selected_type = (
            self.data.get(self.add_prefix("category_type"))
            or self.initial.get("category_type")
        )
        if selected_type:
            specific_names = (
                categories.filter(type=selected_type)
                .exclude(typePrecision__isnull=True)
                .exclude(typePrecision="")
                .order_by("typePrecision")
                .values_list("typePrecision", flat=True)
                .distinct()
            )
            self.fields["specific_name"].choices = [
                ("", "Select a specific name"),
                *((name, name) for name in specific_names),
            ]


    def clean(self):
        cleaned_data = super().clean()
        category_type = cleaned_data.get("category_type")
        specific_name = cleaned_data.get("specific_name")
        if not category_type:
            cleaned_data["category"] = None
            return cleaned_data

        matching_categories = TransactionCategories.objects.filter(
            idutilisateur=self.user,
            type=category_type,
        )
        if specific_name:
            category = matching_categories.filter(
                typePrecision=specific_name
            ).first()
        else:
            category = matching_categories.filter(
                Q(typePrecision__isnull=True) | Q(typePrecision="")
            ).first()
            if category is None:
                self.add_error(
                    "specific_name",
                    "Select a specific name for this category type.",
                )

        if category is None and specific_name:
            self.add_error(
                "specific_name",
                "Select a valid specific name for this category type.",
            )
        cleaned_data["category"] = category
        return cleaned_data


class DebitTransactionForm(TransactionEntryForm):
    debit_asset = AssetChoiceField(
        queryset=Asset.objects.none(),
        label="Account to debit",
        empty_label="Select an account",
    )

    def __init__(self, *args, user, prefix="debit", **kwargs):
        super().__init__(*args, user=user, prefix=prefix, **kwargs)
        self.fields["debit_asset"].queryset = Asset.objects.filter(
            user=user
        ).order_by("type", "pk")
        self.order_fields(
            ["debit_asset", "amount", "category_type", "specific_name"]
        )

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        debit_asset = self.cleaned_data.get("debit_asset")
        if debit_asset and amount > Decimal(str(debit_asset.value)):
            raise ValidationError("The amount exceeds the available balance.")
        return amount


class CreditTransactionForm(TransactionEntryForm):
    credit_asset = AssetChoiceField(
        queryset=Asset.objects.none(),
        label="Account to credit",
        empty_label="Select an account",
    )

    def __init__(self, *args, user, prefix="credit", **kwargs):
        super().__init__(*args, user=user, prefix=prefix, **kwargs)
        self.fields["credit_asset"].queryset = Asset.objects.filter(
            user=user
        ).order_by("type", "pk")
        self.order_fields(
            ["credit_asset", "amount", "category_type", "specific_name"]
        )


class TransferTransactionForm(TransactionEntryForm):
    source_asset = AssetChoiceField(
        queryset=Asset.objects.none(),
        label="Account to transfer from",
        empty_label="Select a source account",
    )
    destination_asset = AssetChoiceField(
        queryset=Asset.objects.none(),
        label="Account to transfer to",
        empty_label="Select a destination account",
    )

    def __init__(self, *args, user, prefix="transfer", **kwargs):
        super().__init__(*args, user=user, prefix=prefix, **kwargs)
        assets = Asset.objects.filter(user=user).order_by("type", "pk")
        self.fields["source_asset"].queryset = assets
        self.fields["destination_asset"].queryset = assets
        self.order_fields(
            [
                "source_asset",
                "destination_asset",
                "amount",
                "category_type",
                "specific_name",
            ]
        )

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        source_asset = self.cleaned_data.get("source_asset")
        if source_asset and amount > Decimal(str(source_asset.value)):
            raise ValidationError("The amount exceeds the available balance.")
        return amount

    def clean(self):
        cleaned_data = super().clean()
        source_asset = cleaned_data.get("source_asset")
        destination_asset = cleaned_data.get("destination_asset")
        if (
            source_asset
            and destination_asset
            and source_asset.pk == destination_asset.pk
        ):
            self.add_error(
                "destination_asset",
                "Choose a different destination account.",
            )
        return cleaned_data


class TransactionCategoryForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["type"].widget.attrs.update(
            {
                "hx-get": reverse("create"),
                "hx-trigger": "input changed delay:200ms",
                "hx-target": "#category-specific-name-options",
                "hx-select": "#category-specific-name-options",
                "hx-swap": "outerHTML",
            }
        )

    def clean(self):
        cleaned_data = super().clean()
        category_type = cleaned_data.get("type")
        specific_name = cleaned_data.get("typePrecision")

        if self.user and category_type:
            existing_categories = TransactionCategories.objects.filter(
                idutilisateur=self.user,
                type=category_type,
            )
            if specific_name:
                existing_categories = existing_categories.filter(
                    typePrecision=specific_name
                )
            else:
                existing_categories = existing_categories.filter(
                    Q(typePrecision__isnull=True) | Q(typePrecision="")
                )

            if existing_categories.exists():
                self.add_error(
                    "typePrecision",
                    "This Category Type is already linked to a specific name. " \
                    "You can't create the same pair twice.",
                )

        return cleaned_data

    class Meta:
        model = TransactionCategories
        fields = ("type", "typePrecision")
        labels = {
            "type": "Category type",
            "typePrecision": "Specific name (optional)",
        }
        widgets = {
            "type": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "list": "category-type-options",
                    "placeholder": "Food expenses",
                }
            ),
            "typePrecision": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "list": "category-specific-name-options",
                    "placeholder": "Weekly grocery shoppings",
                }
            ),
        }
