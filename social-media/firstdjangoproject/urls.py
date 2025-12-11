# firstdjangoproject/urls.py

from django.conf import settings
from django.conf.urls.static import static
# myproject/urls.py

from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('admin/', admin.site.urls),

    # Authentication URLs
    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # App URLs
    # The 'home' page and page management
    path('', include('apps.urls')),
    
    # Facebook agent URLs (dashboards, etc.)
    path('facebook/', include('facebook_agent.urls')),
    path('instagram/', include('instagram_agent.urls')),
]

# Your static and media file configuration can remain the same
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)