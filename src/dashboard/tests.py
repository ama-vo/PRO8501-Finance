from datetime import date, datetime
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Asset.models import AssetSnapshot, CurrentAccount, SavingAccount
from authentification.models import FinanceUser


class DashboardViewTests(TestCase):
    def test_dashboard_requires_authentication(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={reverse("dashboard")}',
        )

    def test_authenticated_user_can_open_dashboard(self):
        user = FinanceUser.objects.create_user(
            username="dashboard-user",
            password="test-password",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/dashboard.html")

    def test_dashboard_charts_only_include_the_users_active_assets(self):
        user = FinanceUser.objects.create_user(
            username="dashboard-owner",
            password="test-password",
        )
        self.client.force_login(user)
        asset = CurrentAccount.objects.create(
            name="Daily account",
            Opendate="2025-01-01",
            value=1250,
            user=user,
        )
        SavingAccount.objects.create(
            name="Savings account",
            Opendate="2025-01-01",
            value=500,
            user=user,
            is_regulate=False,
            ceilling=0,
            gross_rate=0,
            net_rate=0,
        )
        asset.value = 1300
        asset.save(update_fields=["value"])
        other_user = FinanceUser.objects.create_user(
            username="other-owner",
            password="test-password",
        )
        other_asset = CurrentAccount.objects.create(
            name="Other account",
            Opendate="2025-01-01",
            value=5000,
            user=other_user,
        )
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["allocation_chart_data"][0]["values"],
            [1300.0, 500.0],
        )
        self.assertEqual(
            response.context["allocation_chart_data"][0]["labels"],
            ["Current account", "Savings account"],
        )
        self.assertEqual(
            response.context["history_chart_data"]["datasets"][0]["data"][-1],
            1800.0,
        )

    def test_history_chart_timestamps_preserve_elapsed_time(self):
        user = FinanceUser.objects.create_user(
            username="dashboard-time-owner",
            password="test-password",
        )
        self.client.force_login(user)
        asset = CurrentAccount.objects.create(
            name="Dated account",
            Opendate=date(2025, 1, 1),
            value=100,
            user=user,
        )
        for day in (2, 12):
            AssetSnapshot.objects.create(
                asset=asset,
                date=timezone.make_aware(
                    datetime(2025, 1, day),
                    timezone.get_current_timezone(),
                ),
                value=Decimal("100.00"),
            )

        response = self.client.get(reverse("dashboard"))
        timestamps = response.context["history_chart_data"]["timestamps"]

        self.assertEqual(len(timestamps), 3)
        self.assertEqual(timestamps[1] - timestamps[0], 24 * 60 * 60 * 1000)
        self.assertEqual(timestamps[2] - timestamps[1], 10 * 24 * 60 * 60 * 1000)
