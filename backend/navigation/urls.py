from django.urls import path
from .views import RoutePlanAPIView

urlpatterns = [
    path("plan/", RoutePlanAPIView.as_view(), name="plan-route"),
]