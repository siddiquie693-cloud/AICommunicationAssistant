"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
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
from django.urls import path, include
from conversations.whatsapp_views import WhatsAppWebhookAPIView
from conversations.phone_views import (
    PhoneWebhookAPIView,
    PhoneCallAPIView,
)

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/", include("core.urls")),
    path("api/navigation/", include("navigation.urls")),
    path("api/actions/", include("actions.urls")),
    path("api/auth/", include("users.urls")),
    path("api/conversations/", include("conversations.urls"),),
    path("api/memories/", include("memory.urls")),
    path(
    "api/whatsapp/webhook/",
    WhatsAppWebhookAPIView.as_view(),
    name="whatsapp-webhook",
    ),
    path(
    "api/phone/webhook/",
    PhoneWebhookAPIView.as_view(),
    name="phone-webhook",
    ),
    path(
    "api/phone/call/",
    PhoneCallAPIView.as_view(),
    name="phone-call",
    ),
]
