"""
URL configuration for taurus_capital project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path


from authentification.views import index, login_user, signup, logout_user
from Asset.views import deleteAsset, getAsset, homePageAsset, tickerSearch

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', index, name='index'),
    path('login/', login_user, name='login'),
    path('signup/', signup, name='signup'),
    path('logout/', logout_user, name='logout'),
    path('market/', include('market.urls')),
    path('asset/', homePageAsset, name='asset'),
    path("ticker_search/", tickerSearch, name="ticker_search"),
    path('asset/delete/<int:asset_id>/', deleteAsset, name='asset_delete'),
    path('asset/get/<int:asset_id>/', getAsset, name="get_asset"),

]

