from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed

COOKIE_SESSAO = "sigv_sessao"


class AutenticacaoCookie(TokenAuthentication):
    def authenticate(self, request):
        token = request.COOKIES.get(COOKIE_SESSAO)
        if not token:
            return None

        try:
            credenciais = self.authenticate_credentials(token)
        except AuthenticationFailed:
            return None

        SessionAuthentication().enforce_csrf(request)
        return credenciais
