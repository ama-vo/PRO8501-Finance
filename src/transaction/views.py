from datetime import datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils import timezone

from Asset.models import Asset, record_asset_value_change

from .forms import (
    CreditTransactionForm,
    DebitTransactionForm,
    HistoryFilterForm,
    TransactionCategoryForm,
    TransferTransactionForm,
)
from .models import HistoryEvent, Transaction, TransactionCategories


def _transaction_category(user, form):
    category = form.cleaned_data["category"]
    category_type = form.cleaned_data["category_type"]
    if category is not None or not category_type:
        return category

    category = (
        TransactionCategories.objects.filter(
            idutilisateur=user,
            type=category_type,
        )
        .filter(Q(typePrecision__isnull=True) | Q(typePrecision=""))
        .first()
    )
    if category is not None:
        return category

    return TransactionCategories.objects.create(
        idutilisateur=user,
        type=category_type,
        typePrecision="",
    )


def _transaction_snapshot_time(transaction_date):
    local_time = timezone.localtime().time()
    transaction_datetime = datetime.combine(transaction_date, local_time)
    return timezone.make_aware(
        transaction_datetime,
        timezone.get_current_timezone(),
    )


def _save_account_transaction(user, form, account_field, is_debit):
    amount = form.cleaned_data["amount"]
    account = form.cleaned_data[account_field]
    transaction_date = form.cleaned_data["date"]
    snapshot_time = _transaction_snapshot_time(transaction_date)

    with transaction.atomic():
        account = (
            Asset.objects.select_for_update()
            .filter(
                pk=account.pk,
                user=user,
                Closedate__isnull=True,
            )
            .first()
        )
        if account is None:
            form.add_error(
                account_field,
                "The account is no longer available.",
            )
            return False
        balance = Decimal(str(account.value))
        if is_debit and amount > balance:
            form.add_error(
                "amount",
                "The amount exceeds the available balance.",
            )
            return False

        account.value = float(balance - amount if is_debit else balance + amount)
        account._skip_asset_snapshot = True
        account.save(update_fields=["value"])
        record_asset_value_change(
            account,
            -amount if is_debit else amount,
            snapshot_time,
        )
        Transaction.objects.create(
            idDebit=account if is_debit else None,
            idCredit=None if is_debit else account,
            idCategories=_transaction_category(user, form),
            name=form.cleaned_data["name"],
            date=transaction_date,
            amount=amount,
        )

    return True


def _save_transfer_transaction(user, form):
    amount = form.cleaned_data["amount"]
    source = form.cleaned_data["source_asset"]
    destination = form.cleaned_data["destination_asset"]
    transaction_date = form.cleaned_data["date"]
    snapshot_time = _transaction_snapshot_time(transaction_date)

    with transaction.atomic():
        locked_accounts = {
            account.pk: account
            for account in Asset.objects.select_for_update()
            .filter(
                user=user,
                pk__in=(source.pk, destination.pk),
                Closedate__isnull=True,
            )
            .order_by("pk")
        }
        source = locked_accounts.get(source.pk)
        destination = locked_accounts.get(destination.pk)
        if source is None:
            form.add_error("source_asset", "The source account is no longer available.")
            return False
        if destination is None:
            form.add_error(
                "destination_asset",
                "The destination account is no longer available.",
            )
            return False

        source_balance = Decimal(str(source.value))
        if amount > source_balance:
            form.add_error(
                "amount",
                "The amount exceeds the available balance.",
            )
            return False

        destination_balance = Decimal(str(destination.value))
        source.value = float(source_balance - amount)
        destination.value = float(destination_balance + amount)
        source._skip_asset_snapshot = True
        destination._skip_asset_snapshot = True
        source.save(update_fields=["value"])
        destination.save(update_fields=["value"])
        record_asset_value_change(source, -amount, snapshot_time)
        record_asset_value_change(destination, amount, snapshot_time)
        Transaction.objects.create(
            idDebit=source,
            idCredit=destination,
            idCategories=_transaction_category(user, form),
            name=form.cleaned_data["name"],
            date=transaction_date,
            amount=amount,
        )

    return True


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
        if "debit-category_type" in request.GET:
            return render(
                request,
                "create/debit.html",
                {
                    "debit_form": DebitTransactionForm(
                        initial={
                            "category_type": request.GET.get(
                                "debit-category_type",
                                "",
                            )
                        },
                        user=request.user,
                    ),
                    "active_tab": "debit",
                },
            )

        if "credit-category_type" in request.GET:
            return render(
                request,
                "create/credit.html",
                {
                    "credit_form": CreditTransactionForm(
                        initial={
                            "category_type": request.GET.get(
                                "credit-category_type",
                                "",
                            )
                        },
                        user=request.user,
                    ),
                    "active_tab": "credit",
                },
            )

        if "transfer-category_type" in request.GET:
            return render(
                request,
                "create/transfer.html",
                {
                    "transfer_form": TransferTransactionForm(
                        initial={
                            "category_type": request.GET.get(
                                "transfer-category_type",
                                "",
                            )
                        },
                        user=request.user,
                    ),
                    "active_tab": "transfer",
                },
            )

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

    debit_form = DebitTransactionForm(user=request.user)
    credit_form = CreditTransactionForm(user=request.user)
    transfer_form = TransferTransactionForm(user=request.user)
    category_form = TransactionCategoryForm(user=request.user)
    active_tab = "transfer"

    if request.method == "POST":
        if request.POST.get("form_type") == "debit":
            debit_form = DebitTransactionForm(request.POST, user=request.user)
            if debit_form.is_valid():
                if _save_account_transaction(
                    request.user,
                    debit_form,
                    "debit_asset",
                    is_debit=True,
                ):
                    messages.success(request, "Debit transaction created.")
                    return redirect("create")
            active_tab = "debit"
        elif request.POST.get("form_type") == "credit":
            credit_form = CreditTransactionForm(request.POST, user=request.user)
            if credit_form.is_valid() and _save_account_transaction(
                request.user,
                credit_form,
                "credit_asset",
                is_debit=False,
            ):
                messages.success(request, "Credit transaction created.")
                return redirect("create")
            active_tab = "credit"
        elif request.POST.get("form_type") == "transfer":
            transfer_form = TransferTransactionForm(
                request.POST,
                user=request.user,
            )
            if transfer_form.is_valid() and _save_transfer_transaction(
                request.user,
                transfer_form,
            ):
                messages.success(request, "Transfer created.")
                return redirect("create")
            active_tab = "transfer"
        else:
            category_form = TransactionCategoryForm(
                request.POST,
                user=request.user,
            )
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
            "debit_form": debit_form,
            "credit_form": credit_form,
            "transfer_form": transfer_form,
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


def _history_row(event):
    is_transfer = (
        event.event_type == HistoryEvent.EventType.TRANSACTION
        and event.from_name
        and event.to_name
    )
    amount = (
        abs(event.amount) if is_transfer and event.amount is not None else event.amount
    )
    if event.event_type == HistoryEvent.EventType.ASSET_CREATED:
        amount_class = "text-white-50"
    elif is_transfer:
        amount_class = "text-white"
    elif amount is not None and amount < 0:
        amount_class = "text-danger"
    elif amount is not None and amount > 0:
        amount_class = "text-success"
    else:
        amount_class = ""

    if event.event_type == HistoryEvent.EventType.ASSET_CREATED:
        display_name = event.name or "Account creation"
    elif event.event_type == HistoryEvent.EventType.ASSET_CLOSED:
        display_name = ""
    else:
        display_name = event.name

    return {
        "event": event,
        "display_name": display_name,
        "amount_display": f"{amount:+.2f}" if amount is not None else "-",
        "amount_class": amount_class,
    }


@login_required(login_url="login")
def historic(request):
    events = HistoryEvent.objects.filter(user=request.user)
    filters = HistoryFilterForm(request.GET, events=events)
    if filters.is_valid():
        values = filters.cleaned_data
        if values["name"]:
            name_filter = Q(name__icontains=values["name"])
            fallback_name = "Account creation"
            if values["name"].casefold() in fallback_name.casefold():
                name_filter |= Q(
                    event_type=HistoryEvent.EventType.ASSET_CREATED,
                    name="",
                )
            events = events.filter(name_filter)

        for field in (
            "date",
            "from_name",
            "to_name",
            "category",
            "sub_category",
        ):
            if values[field] not in (None, ""):
                events = events.filter(**{field: values[field]})

        amount_filter = values["amount"]
        if amount_filter is not None:
            transfer_query = Q(
                event_type=HistoryEvent.EventType.TRANSACTION,
                from_name__gt="",
                to_name__gt="",
            )
            if amount_filter > 0:
                events = events.filter(
                    Q(amount=amount_filter)
                    | (transfer_query & Q(amount=-amount_filter))
                )
            else:
                events = events.filter(amount=amount_filter).exclude(transfer_query)
    else:
        events = events.none()

    history_rows = [_history_row(event) for event in events]
    return render(
        request,
        "historic.html",
        {"filters": filters, "history_rows": history_rows},
    )
