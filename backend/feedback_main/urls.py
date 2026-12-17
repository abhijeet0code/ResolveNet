from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/posts/',include('posts.urls')),
    path('api/search/', include('search.urls')),
    path('api/government/', include('government.urls')),
    path('api/organizations/', include('organizations.urls')),
    path('api/notifications/', include('notifications.urls')),
]