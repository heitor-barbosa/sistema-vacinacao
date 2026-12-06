import json
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.middleware.csrf import get_token, rotate_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import generics, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .autenticacao import AutenticacaoCookie, COOKIE_SESSAO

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
    def autenticar(self, request):
        if not captcha_valido(request.data.get("captcha")):
            raise ValidationError({"detail": "Não foi possível confirmar que você é humano. Refaça a verificação."})

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data["user"]

    def post(self, request, *args, **kwargs):
        conta = self.autenticar(request)
        token, _ = Token.objects.get_or_create(user=conta)
        return Response({"token": token.key, "usuario": conta.get_username(), "perfil": conta.perfil})


@method_decorator(never_cache, name="dispatch")
class SessaoAPIView(LoginAPIView):
    authentication_classes = [AutenticacaoCookie]

    def get(self, request, *args, **kwargs):
        conta = request.user
        sessao = {"usuario": conta.get_username(), "perfil": conta.perfil} if conta.is_authenticated else None
        return Response({"sessao": sessao, "csrf": get_token(request)})

    def post(self, request, *args, **kwargs):
        # A autenticação por cookie já confere CSRF quando há uma sessão válida.
        if not request.user.is_authenticated:
            SessionAuthentication().enforce_csrf(request)
        conta = self.autenticar(request)
        token, _ = Token.objects.get_or_create(user=conta)
        rotate_token(request)
        resposta = Response({
            "sessao": {"usuario": conta.get_username(), "perfil": conta.perfil},
            "csrf": get_token(request),
        })
        resposta.set_cookie(
            COOKIE_SESSAO, token.key, max_age=settings.SESSION_COOKIE_AGE,
            httponly=True, secure=settings.SESSION_COOKIE_SECURE,
            samesite=settings.SESSION_COOKIE_SAMESITE, path="/api/",
        )
        return resposta


class LogoutAPIView(generics.GenericAPIView):
    # Apaga o token: a sessão deixa de valer mesmo que o navegador ainda o tenha guardado.
    # Vale também para os pacientes, que a permissão padrão recusa.
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        Token.objects.filter(user=request.user).delete()
        resposta = Response(status=status.HTTP_204_NO_CONTENT)
        if COOKIE_SESSAO in request.COOKIES:
            resposta.delete_cookie(COOKIE_SESSAO, path="/api/", samesite=settings.SESSION_COOKIE_SAMESITE)
        return resposta
