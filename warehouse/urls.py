from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView

from . import views
from .serializers import LoginSerializer

urlpatterns = [
    path("", views.health),
    path("health/", views.health),
    path("api/auth/login/", TokenObtainPairView.as_view(serializer_class=LoginSerializer)),
    path("api/auth/me/", views.MeView.as_view()),
    path("api/warehouse/map/", views.MapView.as_view()),
    path("api/warehouse/load/", views.LoadView.as_view()),
    path("api/warehouse/<str:code>/unload/", views.UnloadView.as_view()),
    path("api/shuttle/", views.ShuttleView.as_view()),
    path("api/dashboard/", views.DashboardView.as_view()),
    path("api/users/", views.UsersView.as_view()),
    path("api/users/<int:user_id>/", views.UserView.as_view()),
]
