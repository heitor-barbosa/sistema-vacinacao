import os
from unittest import mock

from django.core.management import call_command
from django.db import IntegrityError
from rest_framework.test import APITestCase

from usuarios.models import Usuario

from .models import Conta

CPF_ADMIN = "52998224725"
CPF_GESTOR = "11144477735"
CPF_PACIENTE = "39053344705"


class ContasAPITests(APITestCase):
    def setUp(self):
        self.admin = Conta.objects.create_superuser(CPF_ADMIN, "Admin", "senha-admin-123")

    def entrar(self, cpf, senha):
        return self.client.post("/api/contas/login/", {"cpf": cpf, "senha": senha}, format="json")

    def usar_token(self, cpf, senha):
        token = self.entrar(cpf, senha).data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def test_senha_e_guardada_somente_como_hash(self):
        self.assertNotEqual(self.admin.password, "senha-admin-123")
        self.assertTrue(self.admin.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(self.admin.check_password("senha-admin-123"))
        self.assertEqual(self.admin.perfil, Conta.Perfil.ADMINISTRADOR)

    def test_login_devolve_token_e_perfil(self):
        response = self.entrar(CPF_ADMIN, "senha-admin-123")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["perfil"], "Administrador")
        self.assertTrue(response.data["token"])
        self.assertNotIn("senha", response.data)

    def test_login_recusa_senha_errada_e_cpf_inexistente(self):
        self.assertEqual(self.entrar(CPF_ADMIN, "senha-errada").status_code, 400)
        self.assertEqual(self.entrar(CPF_GESTOR, "senha-admin-123").status_code, 400)

    def test_login_recusa_paciente_e_conta_inativa(self):
        paciente = Usuario.objects.create(
            nome="Maria", cpf=CPF_PACIENTE, data_nascimento="2000-05-20", sexo="F",
            logradouro="Rua A", numero=10, setor="Centro", cidade="Goiânia", uf="GO",
        )
        Conta.objects.create_user(
            CPF_PACIENTE, "Maria", "senha-paciente-123", Conta.Perfil.PACIENTE, usuario=paciente
        )
        self.assertEqual(self.entrar(CPF_PACIENTE, "senha-paciente-123").status_code, 400)

        self.admin.is_active = False
        self.admin.save()
        self.assertEqual(self.entrar(CPF_ADMIN, "senha-admin-123").status_code, 400)

    def test_administrador_cadastra_gestor(self):
        self.usar_token(CPF_ADMIN, "senha-admin-123")
        response = self.client.post(
            "/api/contas/gestores/",
            {"cpf": CPF_GESTOR, "nome": "Gestor", "senha": "senha-gestor-123"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["perfil"], "Gestor")
        self.assertNotIn("senha", response.data)

        self.client.credentials()
        self.assertEqual(self.entrar(CPF_GESTOR, "senha-gestor-123").status_code, 200)

    def test_somente_administrador_cadastra_gestor(self):
        dados = {"cpf": CPF_GESTOR, "nome": "Gestor", "senha": "senha-gestor-123"}
        self.assertEqual(self.client.post("/api/contas/gestores/", dados, format="json").status_code, 401)

        Conta.objects.create_user("39053344705", "Outro", "senha-outro-123", Conta.Perfil.GESTOR)
        self.usar_token("39053344705", "senha-outro-123")
        self.assertEqual(self.client.post("/api/contas/gestores/", dados, format="json").status_code, 403)
        self.assertFalse(Conta.objects.filter(cpf=CPF_GESTOR).exists())

    def test_cadastro_de_gestor_valida_cpf_e_senha(self):
        self.usar_token(CPF_ADMIN, "senha-admin-123")
        for campo, valor in [("cpf", "12345678900"), ("cpf", CPF_ADMIN), ("senha", "curta")]:
            with self.subTest(campo=campo, valor=valor):
                dados = {"cpf": CPF_GESTOR, "nome": "Gestor", "senha": "senha-gestor-123", campo: valor}
                response = self.client.post("/api/contas/gestores/", dados, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn(campo, response.data)

    def test_conta_paciente_exige_paciente_vinculado(self):
        with self.assertRaises(IntegrityError):
            Conta.objects.create_user(CPF_PACIENTE, "Maria", "senha-123456", Conta.Perfil.PACIENTE)

    def test_createsuperuser_cria_administrador(self):
        with mock.patch.dict(os.environ, {"DJANGO_SUPERUSER_PASSWORD": "senha-nova-123"}):
            call_command(
                "createsuperuser", interactive=False, cpf=CPF_GESTOR, nome="Novo admin", verbosity=0
            )
        conta = Conta.objects.get(cpf=CPF_GESTOR)
        self.assertEqual(conta.perfil, Conta.Perfil.ADMINISTRADOR)
        self.assertTrue(conta.check_password("senha-nova-123"))
