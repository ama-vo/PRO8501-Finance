from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import TransactionCategoryForm
from .models import TransactionCategories


@login_required(login_url="login")
def create(request):
    category_form = TransactionCategoryForm()
    active_tab = "debit"

    if request.method == "POST":
        category_form = TransactionCategoryForm(request.POST)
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

    return render(
        request,
        "create.html",
        {
            "category_form": category_form,
            "active_tab": active_tab,
            "category_types": category_types,
        },
    )


@login_required(login_url="login")
def historic(request):
    return render(request, "historic.html")