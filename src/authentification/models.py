from django.contrib.auth.models import AbstractUser
from django.db import models


class FinanceUser(AbstractUser):
    # id = models.AutoField(primary_key=True)

    # email = models.EmailField()
    # last_name = models.CharField(max_length=150)
    # first_name = models.CharField(max_length=150)

    country = models.CharField(max_length=100, default="France")

    address = models.CharField(max_length=255, blank=True, default="")

    phone = models.CharField(max_length=20, blank=True, default="")

    totp_secret = models.CharField(max_length=64, blank=True, default="")
    riskProfile = models.CharField(
        max_length=1,
        choices=[
            ("1", "1"),
            ("2", "2"),
            ("3", "3"),
            ("4", "4"),
            ("5", "5"),
            ("6", "6"),
        ],
        default="1",
    )


class Institution(models.Model):
    TYPE_CHOICES = [
        ("bank", "Bank"),
        ("broker", "Broker"),
        ("insurer", "Insurer"),
        ("asset_manager", "Asset management company"),
        ("fintech", "FinTech platform"),
    ]

    name = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="France")
    type = models.CharField(max_length=100, choices=TYPE_CHOICES)
