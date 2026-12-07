from django.contrib import admin
from django.urls import include, path
from taurus_capital.views import custom_404, custom_500
from authentification.views import index, login_user, signup, logout_user
from Asset.views import deleteAsset, getAsset, homePageAsset, tickerSearch

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', index, name='index'),
    path('login/', login_user, name='login'),
    path('signup/', signup, name='signup'),
    path('logout/', logout_user, name='logout'),
    path('totp/', include('authentification.urls')),
    path('market/', include('market.urls')),
    path('transaction/', include('transaction.urls')),
    path('asset/', homePageAsset, name='asset'),
    path("ticker_search/", tickerSearch, name="ticker_search"),
    path('asset/delete/<int:asset_id>/', deleteAsset, name='asset_delete'),
    path('asset/get/<int:asset_id>/', getAsset, name="get_asset"),
    path('alerts/', include('alerts.urls')),
]

handler404 = custom_404
handler500 = custom_500
