from django import forms

from .models import TransactionCategories


class TransactionCategoryForm(forms.ModelForm):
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
                    "placeholder": "Weekly grocery shoppings",
                }
            ),
        }
