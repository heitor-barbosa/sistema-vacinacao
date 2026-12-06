import io
import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase

from contas.models import Conta
from usuarios.models import Usuario

from .views import captcha_valido

CPF_OPERADOR = "52998224725"
CPF_PACIENTE = "39053344705"


class LoginAPITests(APITestCase):
    def setUp(self):
        # O username do AUTH_USER_MODEL é o CPF; o perfil Gestor é o operador padrão.
        Conta.objects.create_user(CPF_OPERADOR, "Operador", "senha-segura", Conta.Perfil.GESTOR)
        # A conferência com a Cloudflare é testada em CaptchaTests; aqui ela aprova ou recusa conforme o teste.
        verificacao = patch("config.views.captcha_valido", return_value=True)
        self.captcha_valido = verificacao.start()
        self.addCleanup(verificacao.stop)

    def entrar(self, senha="senha-segura", cpf=CPF_OPERADOR):
        dados = {"username": cpf, "password": senha, "captcha": "token-do-widget"}
        return self.client.post("/api/login/", dados, format="json")

    def test_api_recusa_acesso_sem_login(self):
        for url in ["/api/usuarios/", "/api/alergias/", "/api/vacinas/", "/api/lotes/", "/api/agendas/", "/api/agendas/hoje/", "/api/agendas/minhas/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)

    def test_login_devolve_token_que_libera_a_api(self):
        response = self.entrar()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["usuario"], CPF_OPERADOR)
        self.assertEqual(response.data["perfil"], "Gestor")
        self.captcha_valido.assert_called_once_with("token-do-widget")

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.client.get("/api/usuarios/").status_code, 200)

    def test_login_recusa_senha_incorreta(self):
        response = self.entrar(senha="errada")
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("token", response.data)

    def test_login_recusa_sem_verificacao_humana_mesmo_com_senha_correta(self):
        self.captcha_valido.return_value = False
        response = self.entrar()
        self.assertEqual(response.status_code, 400)
        self.assertIn("humano", str(response.data["detail"]))
        self.assertFalse(Token.objects.exists())

    def test_logout_invalida_o_token(self):
        token = self.entrar().data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

        self.assertEqual(self.client.post("/api/logout/").status_code, 204)
        self.assertFalse(Token.objects.exists())
        self.assertEqual(self.client.get("/api/usuarios/").status_code, 401)

    def test_paciente_entra_e_sai(self):
        paciente = Usuario.objects.create(
            nome="Maria", cpf=CPF_PACIENTE, data_nascimento="2000-05-20", sexo="F",
            logradouro="Rua A", numero=10, setor="Centro", cidade="Goiânia", uf="GO",
        )
        Conta.objects.create_user(CPF_PACIENTE, "Maria", "senha-segura", Conta.Perfil.PACIENTE, usuario=paciente)

        response = self.entrar(cpf=CPF_PACIENTE)
        self.assertEqual(response.data["perfil"], "Paciente")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.client.get("/api/agendas/minhas/").status_code, 200)
        self.assertEqual(self.client.get("/api/usuarios/").status_code, 403)
        self.assertEqual(self.client.post("/api/logout/").status_code, 204)

    def test_logout_exige_login(self):
        self.assertEqual(self.client.post("/api/logout/").status_code, 401)


@override_settings(
    SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True,
    CSRF_TRUSTED_ORIGINS=["https://sigv-vacinacao.duckdns.org"],
)
class SessaoAPITests(APITestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        Conta.objects.create_user(CPF_OPERADOR, "Operador", "senha-segura", Conta.Perfil.GESTOR)
        self.dados = {"username": CPF_OPERADOR, "password": "senha-segura", "captcha": "token-do-widget"}
        self.origem = {"HTTP_ORIGIN": "https://sigv-vacinacao.duckdns.org"}

    @patch("config.views.captcha_valido", return_value=True)
    def test_cookie_autentica_e_recarrega_a_sessao_com_protecao_csrf(self, _captcha):
        inicial = self.client.get("/api/sessao/")
        self.assertIsNone(inicial.data["sessao"])
        self.assertEqual(self.client.post("/api/sessao/", self.dados, format="json", **self.origem).status_code, 403)

        login = self.client.post(
            "/api/sessao/", self.dados, format="json", HTTP_X_CSRFTOKEN=inicial.data["csrf"], **self.origem,
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.data["sessao"], {"usuario": CPF_OPERADOR, "perfil": "Gestor"})
        self.assertEqual(set(login.data), {"sessao", "csrf"})
        self.assertIn("no-store", login["Cache-Control"])
        cookie = login.cookies["sigv_sessao"]
        self.assertTrue(cookie["httponly"])
        self.assertTrue(cookie["secure"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["path"], "/api/")
        self.assertNotEqual(inicial.cookies["csrftoken"].value, login.cookies["csrftoken"].value)

        self.assertEqual(self.client.get("/api/sessao/").data["sessao"], login.data["sessao"])
        self.assertEqual(self.client.get("/api/usuarios/").status_code, 200)
        self.assertEqual(self.client.post("/api/logout/", **self.origem).status_code, 403)
        self.assertEqual(self.client.post(
            "/api/logout/", HTTP_ORIGIN="https://outro.example", HTTP_X_CSRFTOKEN=login.data["csrf"],
        ).status_code, 403)
        self.assertTrue(Token.objects.exists())

        logout = self.client.post("/api/logout/", HTTP_X_CSRFTOKEN=login.data["csrf"], **self.origem)
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(logout.cookies["sigv_sessao"]["max-age"], 0)
        self.assertFalse(Token.objects.exists())
        self.assertIsNone(self.client.get("/api/sessao/").data["sessao"])
        self.assertEqual(self.client.get("/api/usuarios/").status_code, 401)


class MetricasTests(APITestCase):
    def test_registra_a_latencia_por_rota_e_status(self):
        self.client.get("/api/vacinas/1/")
        self.client.get("/api/rota-que-nao-existe/")

        response = self.client.get("/metrics")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'api_latencia_segundos_count{rota="api/vacinas/<int:pk>/",status="401"}')
        self.assertContains(response, 'api_latencia_segundos_count{rota="inexistente",status="404"}')
        self.assertNotContains(response, 'rota="metrics"')


@override_settings(TURNSTILE_SECRET_KEY="chave-secreta")
class CaptchaTests(SimpleTestCase):
    def resposta_cloudflare(self, conteudo):
        return io.BytesIO(json.dumps(conteudo).encode())

    @patch("config.views.urlopen")
    def test_aceita_quando_a_cloudflare_confirma(self, urlopen):
        urlopen.return_value = self.resposta_cloudflare({"success": True})
        self.assertTrue(captcha_valido("token"))
        corpo = urlopen.call_args.kwargs["data"].decode()
        self.assertIn("secret=chave-secreta", corpo)
        self.assertIn("response=token", corpo)

    @patch("config.views.urlopen")
    def test_recusa_quando_a_cloudflare_nega(self, urlopen):
        urlopen.return_value = self.resposta_cloudflare({"success": False, "error-codes": ["invalid-input-response"]})
        self.assertFalse(captcha_valido("token"))

    @patch("config.views.urlopen", side_effect=OSError("sem conexão"))
    def test_recusa_quando_a_cloudflare_nao_responde(self, urlopen):
        self.assertFalse(captcha_valido("token"))

    @patch("config.views.urlopen")
    def test_recusa_sem_token_sem_consultar_a_cloudflare(self, urlopen):
        self.assertFalse(captcha_valido(""))
        self.assertFalse(captcha_valido(None))
        urlopen.assert_not_called()

    @override_settings(TURNSTILE_SECRET_KEY="")
    @patch("config.views.urlopen")
    def test_recusa_sem_chave_secreta_configurada(self, urlopen):
        self.assertFalse(captcha_valido("token"))
        urlopen.assert_not_called()
