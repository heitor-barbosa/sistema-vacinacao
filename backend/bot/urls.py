from django.urls import path

from .views import (
    AgendaCancelarAPIView,
    AgendaListCreateAPIView,
    CadastroAPIView,
    ContaAPIView,
    EntrarAPIView,
    SairAPIView,
    VacinaListAPIView,
)

urlpatterns = [
    path("bot/cadastro/", CadastroAPIView.as_view(), name="bot-cadastro"),
    path("bot/entrar/", EntrarAPIView.as_view(), name="bot-entrar"),
    path("bot/sair/", SairAPIView.as_view(), name="bot-sair"),
    path("bot/conta/", ContaAPIView.as_view(), name="bot-conta"),
    path("bot/vacinas/", VacinaListAPIView.as_view(), name="bot-vacinas"),
    path("bot/agendas/", AgendaListCreateAPIView.as_view(), name="bot-agendas"),
    path("bot/agendas/<int:pk>/cancelar/", AgendaCancelarAPIView.as_view(), name="bot-agenda-cancelar"),
]
