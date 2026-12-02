from django import forms
from django.db.models import Q
from django.urls import reverse

from .models import TransactionCategories


class TransactionCategoryForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["type"].widget.attrs.update(
            {
                "hx-get": reverse("create"),
                "hx-trigger": "change",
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
                    "This Category Type is already linked to a specific name." \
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
