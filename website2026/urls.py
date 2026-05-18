from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from django.views.generic import RedirectView
from . import views

urlpatterns = [
    path('admin/', RedirectView.as_view(pattern_name='admin_dashboard')),
    path('magasin/', include('magasin.urls')),
    path('blog/', include('blog.urls')),
    path('miniprojet/', include('miniprojet.urls')),
    path('', include('miniprojet.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
     path('api-auth/', include('rest_framework.urls')),
     path('api-auth/', include('rest_framework.urls')),
path('emag/', include('emag.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)