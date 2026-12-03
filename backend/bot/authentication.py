from hmac import compare_digest

from django.conf import settings
from rest_framework import permissions
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from contas.models import Conta


class BotAuthentication(BaseAuthentication):
    """Aceita somente o bot, pela chave secreta, e identifica a conta pelo chat do Telegram."""

    def authenticate(self, request):
        chave = request.headers.get("X-Bot-Key", "")
        if not settings.BOT_API_KEY or not compare_digest(chave, settings.BOT_API_KEY):
            raise AuthenticationFailed("Chave do bot inválida.")

        chat_id = request.headers.get("X-Telegram-Chat-Id", "")
        if not chat_id.lstrip("-").isdigit():
            raise AuthenticationFailed("Informe o chat do Telegram.")

        # Sem conta vinculada, o chat só pode se cadastrar ou entrar.
        conta = Conta.objects.filter(telegram_chat_id=chat_id, is_active=True).first()
        return conta, int(chat_id)

    def authenticate_header(self, request):
        return "Bot"


class ContaVinculada(permissions.BasePermission):
    message = "Entre com o seu CPF e senha antes de usar este comando."

    def has_permission(self, request, view):
        return request.user is not None
