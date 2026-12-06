from datetime import date, datetime, time
from decimal import Decimal

from django.db import models
from django.db.models import F
from django.utils import timezone
from authentification.models import FinanceUser
import yfinance as yf
from django.db.models import Sum
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver



class Asset(models.Model):

    class Asset_Type(models.TextChoices):
        CA = 'Current Account' 
        SA = 'Savings Accounts'
        TW = 'Tax Wrappers' 
        SC = 'Stocks' 
        PE = 'Private Equity'
        PP = 'Personal Property' 
        RE = 'Real Estate'


    class Devise(models.TextChoices):
        EUR = 'Euro', '€'
        USD = 'US Dollar', '$'
        GBP = 'British Pound', '£'
        JPY = 'Japanese Yen', '¥'
        CHF = 'Swiss Franc', 'CHF' 
        CAD = 'Canadian Dollar', 'CA$' 
            

    name = models.CharField(max_length=100)
    type = models.CharField(max_length=19, choices=Asset_Type)
    Opendate = models.DateField()
    Closedate = models.DateField(blank=True, null=True)
    value = models.FloatField(default=0)
    devise = models.CharField(choices=Devise, default=Devise.EUR)
    user = models.ForeignKey( FinanceUser, on_delete=models.CASCADE, related_name="actif")

    def __str__(self):
         return self.name


class AssetSnapshot(models.Model):
    asset = models.ForeignKey(
        Asset,
        on_delete=models.CASCADE,
        related_name="snapshots",
    )
    date = models.DateTimeField(default=timezone.now)
    value = models.DecimalField(max_digits=18, decimal_places=2)

    class Meta:
        ordering = ("date", "pk")


def record_asset_snapshot(asset, captured_at=None):
    value = Decimal(str(asset.value)).quantize(Decimal("0.01"))
    return AssetSnapshot.objects.create(
        asset_id=asset.pk,
        date=captured_at or timezone.now(),
        value=value,
    )


def record_asset_value_change(asset, delta, effective_at):
    delta = Decimal(str(delta)).quantize(Decimal("0.01"))
    previous_snapshot = (
        AssetSnapshot.objects.filter(asset_id=asset.pk, date__lte=effective_at)
        .order_by("-date", "-pk")
        .first()
    )
    if previous_snapshot is not None:
        effective_value = previous_snapshot.value + delta
    else:
        next_snapshot = (
            AssetSnapshot.objects.filter(asset_id=asset.pk, date__gt=effective_at)
            .order_by("date", "pk")
            .first()
        )
        effective_value = (
            next_snapshot.value + delta
            if next_snapshot is not None
            else Decimal(str(asset.value))
        )

    AssetSnapshot.objects.filter(
        asset_id=asset.pk,
        date__gt=effective_at,
    ).update(value=F("value") + delta)
    return AssetSnapshot.objects.create(
        asset_id=asset.pk,
        date=effective_at,
        value=effective_value.quantize(Decimal("0.01")),
    )


class CurrentAccount(Asset):

    interest_rate = models.FloatField(blank=True, null=True)

    def save(self, *args, **kwargs):
        self.type = Asset.Asset_Type.CA
        super().save(*args, **kwargs)

    def __str__(self):
             return self.name
class SavingAccount(Asset):

    is_regulate = models.BooleanField()
    ceilling = models.FloatField()
    gross_rate = models.FloatField() 
  

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.SA
            super().save(*args, **kwargs)

    def __str__(self):
             return self.name

class TaxWrapper(Asset):

    class TaxWrapper_Type(models.TextChoices):

        PEA = 'PEA', 'Equity Savings Plan'
        CTO = 'CTO','Ordinary Securities Account'
        LI = 'LI','Life Insurance'
        PER = 'PER','Retirement Savings Plan'

    tax_wrapper_type = models.CharField(choices=TaxWrapper_Type)
    cash_balance = models.FloatField()

    def securities_total(self):
        return Security.objects.filter(taxwrapper_link=self).aggregate(total=Sum("value"))["total"] or 0

    @property
    def active_securities(self):
        return self.security.filter(Closedate__isnull=True)

    def save(self, *args, **kwargs):
        self.type = Asset.Asset_Type.TW
        super().save(*args, **kwargs)

    def __str__(self):
             return self.name
    
class Security(Asset):

    class Securities_Type(models.TextChoices):

        SS = 'SS', 'Single Stock'
        ETF = 'ETF','Exchange Traded Fund'
        CRY = 'CRY','Cryptocurrencies' 
    ticker_code = models.CharField(max_length=12)
    shares_count = models.FloatField()
    security_type = models.CharField(choices=Securities_Type)
    taxwrapper_link = models.ForeignKey(TaxWrapper,on_delete=models.CASCADE, related_name='security' )

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.SC
            history = yf.Ticker(self.ticker_code).history(start=self.Opendate, period="5d")
            stock_price = history['Close'].iloc[0]
            self.shares_count = round(float(self.value) / stock_price, 3)

            super().save(*args, **kwargs)

    def __str__(self):
             return self.name
            
class PrivateEquity(Asset):
  
    codeLEI = models.CharField(max_length=20)
    numberFundUnit = models.FloatField()

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.PE
            super().save(*args, **kwargs)

    def __str__(self):
             return self.name
class Furniture(Asset): 


    address = models.CharField(max_length=255, null=True)
    sellingPrice = models.FloatField(null=True)

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.PP
            super().save(*args, **kwargs)

    def __str__(self):
             return self.name

class RealEstate(Asset):

    address = models.CharField(max_length=255)
    sellingPrice = models.FloatField(null=True)

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.RE
            super().save(*args, **kwargs)

    def __str__(self):
             return self.name


@receiver(pre_save, sender=TaxWrapper)
def compute_wrapper_value(sender, instance, **kwargs):
    instance.value = instance.cash_balance
    if instance.pk:
        instance.value += instance.securities_total()


@receiver(post_save, sender=Security)
def tax_wrapper_value_update(sender,instance, **kwargs):

     instance.taxwrapper_link.save()

@receiver(post_delete,sender=Security)
def tax_wrapper_on_delete_security(sender,instance,**kwargs):
     tax_wrapper = TaxWrapper.objects.filter(pk=instance.taxwrapper_link).first()
     if tax_wrapper:
          tax_wrapper.save()


@receiver(pre_save)
def capture_previous_asset_value(sender, instance, **kwargs):
    if not isinstance(instance, Asset):
        return
    if sender is Asset and instance.__class__ is not Asset:
        return

    instance._previous_snapshot_value = (
        Asset.objects.filter(pk=instance.pk)
        .values_list("value", flat=True)
        .first()
        if instance.pk
        else None
    )


@receiver(post_save)
def snapshot_asset_value_change(sender, instance, created, **kwargs):
    if not isinstance(instance, Asset):
        return
    if sender is Asset and instance.__class__ is not Asset:
        return
    if getattr(instance, "_skip_asset_snapshot", False):
        return

    previous_value = getattr(instance, "_previous_snapshot_value", None)
    if (
        not created
        and previous_value is not None
        and Decimal(str(previous_value)) == Decimal(str(instance.value))
    ):
        return

    captured_at = None
    if created:
        opening_date = instance.Opendate
        if isinstance(opening_date, str):
            opening_date = date.fromisoformat(opening_date)
        opening_time = datetime.combine(opening_date, time.min)
        captured_at = timezone.make_aware(
            opening_time,
            timezone.get_current_timezone(),
        )
    record_asset_snapshot(instance, captured_at=captured_at)
