from django.urls import path

from .views import (
    DeviceActionCreateAPIView,
    DeviceActionChallengeAPIView,
    DeviceActionAuthorizeAPIView,
    DeviceActionStartAPIView,
    DeviceActionCompleteAPIView,
    DevicePollChallengeAPIView,
    DeviceActionPollAPIView,
)

urlpatterns = [
    path("create/", DeviceActionCreateAPIView.as_view(), name="action-create"),
    path("challenge/", DeviceActionChallengeAPIView.as_view(), name="action-challenge"),
    path("authorize/", DeviceActionAuthorizeAPIView.as_view(), name="action-authorize"),
    path("start/", DeviceActionStartAPIView.as_view(), name="action-start"),
    path("complete/", DeviceActionCompleteAPIView.as_view(), name="action-complete"),
    path(
        "poll-challenge/",
        DevicePollChallengeAPIView.as_view(),
        name="action-poll-challenge",
    ),
    path(
        "poll/",
        DeviceActionPollAPIView.as_view(),
        name="action-poll",
    ),
]