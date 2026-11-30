from django.db import models
from authentification.models import FinanceUser
import yfinance as yf



class Asset(models.Model):

    class Asset_Type(models.TextChoices):
        CA = 'Current Account' 
        SA = 'Savings Accounts'
        TW = 'Tax Wrappers' 
        SC = 'Stocks' 
        PE = 'Private Equity'
        CRY = 'Cryptocurrency'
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


class CurrentAccount(Asset):

    interest_rate = models.FloatField(blank=True, null=True)

    def save(self, *args, **kwargs):
        self.type = Asset.Asset_Type.CA
        super().save(*args, **kwargs)

class SavingAccount(Asset):

    is_regulate = models.BooleanField()
    ceilling = models.FloatField()
    gross_rate = models.FloatField() 
    net_rate = models.FloatField()

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.SA
            super().save(*args, **kwargs)

class TaxWrapper(Asset):

    class TaxWrapper_Type(models.TextChoices):

        PEA = 'Equity Savings Plan'
        CTO = 'Ordinary Securities Account'
        LI = 'Life Insurance'
        PER = 'Retirement Savings Plan'

    subscription_date = models.DateField()
    cash_balance = models.FloatField()

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.TW
            super().save(*args, **kwargs)
class Security(Asset):

    class Securities_Type(models.TextChoices):

        SS = 'SS', 'Single Stock'
        ETF = 'ETF','Exchange Traded Fund'
        BO = 'Bond' 
    ticker_code = models.CharField(max_length=12)
    shares_count = models.FloatField()
    security_type = models.CharField(choices=Securities_Type)
    taxwrapper_link = models.ForeignKey(TaxWrapper,on_delete=models.CASCADE, related_name='security' )

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.SC
            stock_price = yf.Ticker(self.ticker_code).history(period="1d")['Close'].iloc[-1]
            self.shares_count = round(float(self.value) / stock_price, 3)

            super().save(*args, **kwargs)
class PrivateEquity(Asset):
  
    codeLEI = models.CharField(max_length=20)
    numberFundUnit = models.FloatField()

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.PE
            super().save(*args, **kwargs)

class Cryptocurrency(Asset):

    codeSlugCoinGecko = models.IntegerField()
    numberFundUnit = models.FloatField()

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.CRY
            super().save(*args, **kwargs)

class Furniture(Asset): 

    BuyingDate = models.DateField()
    address = models.CharField(max_length=255, null=True)
    sellingPrice = models.FloatField(null=True)

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.PP
            super().save(*args, **kwargs)

class RealEstate(Asset):

    address = models.CharField(max_length=255)
    sellingPrice = models.FloatField(null=True)

    def save(self, *args, **kwargs):
            self.type = Asset.Asset_Type.RE
            super().save(*args, **kwargs)
