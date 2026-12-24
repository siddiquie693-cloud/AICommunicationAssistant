
from django.urls import path

from .views import (
    DeviceActionCreateAPIView,
    DeviceActionChallengeAPIView,
    DeviceActionAuthorizeAPIView,
)

urlpatterns = [
    path("create/", DeviceActionCreateAPIView.as_view(), name="action-create"),
    path("challenge/", DeviceActionChallengeAPIView.as_view(), name="action-challenge"),
    path("authorize/", DeviceActionAuthorizeAPIView.as_view(), name="action-authorize"),
]