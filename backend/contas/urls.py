from django.urls import path

from .views import GestorCreateAPIView, LoginAPIView

urlpatterns = [
    path("contas/login/", LoginAPIView.as_view(), name="conta-login"),
    path("contas/gestores/", GestorCreateAPIView.as_view(), name="conta-gestores"),
]
