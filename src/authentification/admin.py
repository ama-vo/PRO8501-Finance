from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from Asset import models

from .models import FinanceUser

# Register your models here.
admin.site.register(FinanceUser, UserAdmin)
admin.site.register(models.Asset)
