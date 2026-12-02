from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import TransactionCategoryForm
from .models import TransactionCategories


def _specific_names_for_user(user, category_type):
    return (
        TransactionCategories.objects.filter(
            idutilisateur=user,
            type=category_type,
        )
        .exclude(typePrecision__isnull=True)
        .exclude(typePrecision="")
        .order_by("typePrecision")
        .values_list("typePrecision", flat=True)
        .distinct()
    )


@login_required(login_url="login")
def create(request):
    if request.headers.get("HX-Request") == "true":
        category_type = request.GET.get("type", "")
        return render(
            request,
            "create/category.html",
            {
                "category_form": TransactionCategoryForm(
                    initial={"type": category_type},
                    user=request.user,
                ),
                "category_types": (),
                "specific_names": _specific_names_for_user(
                    request.user,
                    category_type,
                ),
                "active_tab": "category",
            },
        )

    category_form = TransactionCategoryForm(user=request.user)
    active_tab = "debit"

    if request.method == "POST":
        category_form = TransactionCategoryForm(request.POST, user=request.user)
        active_tab = "category"

        if category_form.is_valid():
            category = category_form.save(commit=False)
            category.idutilisateur = request.user
            category.save()
            messages.success(request, "Category created successfully.")
            return redirect("create")

    category_types = (
        TransactionCategories.objects.filter(idutilisateur=request.user)
        .order_by("type")
        .values_list("type", flat=True)
        .distinct()
    )
    category_type = category_form["type"].value()
    return render(
        request,
        "create.html",
        {
            "category_form": category_form,
            "active_tab": active_tab,
            "category_types": category_types,
            "specific_names": (
                _specific_names_for_user(request.user, category_type)
                if category_type
                else ()
            ),
        },
    )


@login_required(login_url="login")
def historic(request):
    return render(request, "historic.html")