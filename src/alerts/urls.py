from django.urls import path

from . import views

urlpatterns = [
    path("", views.alert_list, name="alerts"),
    path("price/<str:symbol>/", views.alert_price, name="alert_price"),
    path("<int:pk>/toggle/", views.alert_toggle, name="alert_toggle"),
    path("<int:pk>/delete/", views.alert_delete, name="alert_delete"),
]
