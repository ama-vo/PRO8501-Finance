from django.contrib import admin
from django.urls import include, path

from authentification.views import index, login_user, logout_user, signup

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', index, name='index'),
    path('login/', login_user, name='login'),
    path('signup/', signup, name='signup'),
    path('logout/', logout_user, name='logout'),
    path('totp/', include('authentification.urls')),
    path('market/', include('market.urls')),
    path('alerts/', include('alerts.urls')),
]
