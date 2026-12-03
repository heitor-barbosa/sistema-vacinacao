import json
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

URL_VERIFICACAO_TURNSTILE = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def captcha_valido(token):
    # Confirma com a Cloudflare que o token do widget "sou humano" é válido e ainda não foi usado.
    if not token or not settings.TURNSTILE_SECRET_KEY:
        return False

    dados = urlencode({"secret": settings.TURNSTILE_SECRET_KEY, "response": token}).encode()
    try:
        with urlopen(URL_VERIFICACAO_TURNSTILE, data=dados, timeout=10) as resposta:
            resultado = json.load(resposta)
    except (OSError, ValueError):
        # Sem resposta da Cloudflare, o login é recusado em vez de liberado.
        return False

    return resultado.get("success") is True


class LoginAPIView(ObtainAuthToken):
    # Confere a verificação humana e depois usuário e senha; devolve o token usado nas demais requisições.
    def post(self, request, *args, **kwargs):
        if not captcha_valido(request.data.get("captcha")):
            raise ValidationError({"detail": "Não foi possível confirmar que você é humano. Refaça a verificação."})

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        conta = serializer.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=conta)
        return Response({"token": token.key, "usuario": conta.get_username(), "perfil": conta.perfil})


class LogoutAPIView(generics.GenericAPIView):
    # Apaga o token: a sessão deixa de valer mesmo que o navegador ainda o tenha guardado.
    # Vale também para os pacientes, que a permissão padrão recusa.
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
