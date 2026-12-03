from django.urls import include, path

from .views import LoginAPIView, LogoutAPIView

urlpatterns = [
    path("api/login/", LoginAPIView.as_view()),
    path("api/logout/", LogoutAPIView.as_view()),
    path("api/", include("usuarios.urls")),
    path("api/", include("vacinacao.urls")),
    path("api/", include("contas.urls")),
    path("api/", include("bot.urls")),
]
