from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import services
from .forms import PriceAlertForm, count_active_alerts
from .models import MAX_ACTIVE_ALERTS, AlertTrigger, PriceAlert, format_price


@login_required
def alert_list(request):
    if request.method == 'POST':
        form = PriceAlertForm(request.POST, user=request.user)
        if form.is_valid():
            alert = form.save()
            if alert.is_reached_by(form.current_price):
                messages.warning(
                    request,
                    f'Alert created, but {alert.symbol} is already at '
                    f'{format_price(form.current_price)}: it will trigger right away.',
                )
            else:
                messages.success(request, f'Alert created for {alert.symbol}.')
            return redirect('alerts')
    else:
        symbol = request.GET.get('symbol', '').strip().upper()
        form = PriceAlertForm(user=request.user, initial={'symbol': symbol})

    context = {
        'form': form,
        'alerts': PriceAlert.objects.filter(user=request.user),
        'triggers': AlertTrigger.objects.filter(alert__user=request.user).select_related('alert')[:10],
        'active_count': count_active_alerts(request.user),
        'max_alerts': MAX_ACTIVE_ALERTS,
    }
    return render(request, 'alerts/alert_list.html', context)


@login_required
@require_GET
def alert_price(request, symbol):
    symbol = symbol.strip().upper()
    if not services.SYMBOL_PATTERN.fullmatch(symbol):
        return JsonResponse({'error': 'Invalid ticker.'}, status=400)
    price = services.current_price(symbol)
    if price is None:
        return JsonResponse({'error': 'Ticker not found.'}, status=404)
    return JsonResponse({'symbol': symbol, 'price': format_price(price)})


@login_required
@require_POST
def alert_toggle(request, pk):
    alert = get_object_or_404(PriceAlert, pk=pk, user=request.user)
    if alert.status == PriceAlert.Status.ACTIVE:
        alert.status = PriceAlert.Status.PAUSED
    elif count_active_alerts(request.user) >= MAX_ACTIVE_ALERTS:
        messages.error(request, f'You already have {MAX_ACTIVE_ALERTS} active alerts.')
        return redirect('alerts')
    else:
        alert.status = PriceAlert.Status.ACTIVE
    alert.save(update_fields=['status'])
    return redirect('alerts')


@login_required
@require_POST
def alert_delete(request, pk):
    alert = get_object_or_404(PriceAlert, pk=pk, user=request.user)
    alert.delete()
    messages.success(request, f'Alert on {alert.symbol} deleted.')
    return redirect('alerts')
