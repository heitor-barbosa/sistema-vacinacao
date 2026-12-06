from django.urls import include, path

from .metricas import exibir_metricas
from .views import LoginAPIView, LogoutAPIView, SessaoAPIView

urlpatterns = [
    # Lida pelo Prometheus. Fica fora de /api/, então o Nginx não a publica.
    path("metrics", exibir_metricas),
    path("api/login/", LoginAPIView.as_view()),
    path("api/sessao/", SessaoAPIView.as_view()),
    path("api/logout/", LogoutAPIView.as_view()),
    path("api/", include("usuarios.urls")),
    path("api/", include("vacinacao.urls")),
    path("api/", include("contas.urls")),
    path("api/", include("bot.urls")),
]
