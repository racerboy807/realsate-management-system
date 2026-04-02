from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from plots import views as plot_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', plot_views.landing_page, name='landing'),
    path('accounts/', include('accounts.urls')),
    path('plots/', include('plots.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
