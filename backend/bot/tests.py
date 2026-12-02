from datetime import date, datetime, time
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from contas.models import Conta
from usuarios.models import Usuario
from vacinacao.models import Agenda, Lote, Vacina
from vacinacao.tests import ignorar_cancelamento_por_horario

CHAVE = "chave-do-bot-nos-testes"
CPF_MARIA = "52998224725"
CPF_JOAO = "11144477735"
CPF_GESTOR = "39053344705"
# Momento atual fixo usado nos testes de data e horário: 27/11/2026, 15:00.
AGORA = timezone.make_aware(datetime(2026, 11, 27, 15, 0))


def criar_paciente(nome, cpf):
    return Usuario.objects.create(
        nome=nome, cpf=cpf, data_nascimento=date(2000, 5, 20), sexo="F",
        logradouro="Rua A", numero=10, setor="Centro", cidade="Goiânia", uf="GO",
    )


@override_settings(BOT_API_KEY=CHAVE)
class BotAPITests(APITestCase):
    def setUp(self):
        # Estes testes criam agendas em datas já passadas; o cancelamento automático por não
        # comparecimento (RN21) é coberto pelos testes do backend em CancelamentoSemComparecimentoTests.
        ignorar_cancelamento_por_horario(self)
        self.maria = criar_paciente("Maria", CPF_MARIA)
        self.joao = criar_paciente("João", CPF_JOAO)
        self.vacina = Vacina.objects.create(titulo="Tríplice", doses=3, periodicidade=3, intervalo=2)
        self.outra_vacina = Vacina.objects.create(titulo="Gripe", doses=1)
        # O agendamento reserva doses do estoque (RN05); a Gripe fica sem lote, indisponível.
        self.lote = Lote.objects.create(
            vacina=self.vacina, numero="L-TESTE", fabricante="Fabricante A",
            validade=date(9999, 12, 31), quantidade=1000,
        )
        self.usar_chat(100)

    def usar_chat(self, chat_id, chave=CHAVE):
        self.client.credentials(HTTP_X_BOT_KEY=chave, HTTP_X_TELEGRAM_CHAT_ID=str(chat_id))

    def cadastrar_maria(self):
        return self.client.post("/api/bot/cadastro/", {
            "cpf": CPF_MARIA, "data_nascimento": "2000-05-20", "senha": "senha-maria-123",
        }, format="json")

    def entrar_como_gestor(self):
        Conta.objects.create_user(CPF_GESTOR, "Gestor", "senha-gestor-123", Conta.Perfil.GESTOR)
        return self.client.post(
            "/api/bot/entrar/", {"cpf": CPF_GESTOR, "senha": "senha-gestor-123"}, format="json"
        )

    def agendar(self, **dados):
        dados = {"vacina": self.vacina.pk, "data": "2026-12-10", "hora": "09:00", **dados}
        with patch("bot.serializers.timezone.localtime", return_value=AGORA):
            return self.client.post("/api/bot/agendas/", dados, format="json")

    def test_recusa_requisicoes_sem_a_chave_do_bot_ou_sem_chat(self):
        for chave, chat_id in [("", 100), ("chave-errada", 100), (CHAVE, ""), (CHAVE, "abc")]:
            with self.subTest(chave=chave, chat_id=chat_id):
                self.usar_chat(chat_id, chave)
                self.assertEqual(self.client.get("/api/bot/vacinas/").status_code, 401)
                self.assertEqual(self.cadastrar_maria().status_code, 401)
        self.assertFalse(Conta.objects.exists())

    @override_settings(BOT_API_KEY="")
    def test_recusa_tudo_quando_a_chave_nao_esta_configurada(self):
        self.usar_chat(100, "")
        self.assertEqual(self.cadastrar_maria().status_code, 401)

    def test_chat_sem_conta_so_pode_cadastrar_ou_entrar(self):
        for url in ["/api/bot/conta/", "/api/bot/vacinas/", "/api/bot/agendas/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post("/api/bot/sair/").status_code, 403)

    def test_paciente_cria_conta_e_fica_vinculado_ao_chat(self):
        response = self.cadastrar_maria()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data, {"cpf": CPF_MARIA, "nome": "Maria", "perfil": "Paciente"})

        conta = Conta.objects.get(cpf=CPF_MARIA)
        self.assertEqual(conta.usuario, self.maria)
        self.assertEqual(conta.telegram_chat_id, 100)
        self.assertTrue(conta.check_password("senha-maria-123"))
        self.assertEqual(self.client.get("/api/bot/conta/").data["nome"], "Maria")

    def test_cadastro_exige_cpf_e_nascimento_corretos_senha_valida_e_conta_nova(self):
        for campo, valor in [
            ("cpf", "39053344705"), ("data_nascimento", "2000-05-21"), ("senha", "curta"),
        ]:
            with self.subTest(campo=campo):
                dados = {"cpf": CPF_MARIA, "data_nascimento": "2000-05-20", "senha": "senha-maria-123"}
                response = self.client.post("/api/bot/cadastro/", {**dados, campo: valor}, format="json")
                self.assertEqual(response.status_code, 400)
        self.assertFalse(Conta.objects.exists())

        self.assertEqual(self.cadastrar_maria().status_code, 201)
        self.assertEqual(self.cadastrar_maria().status_code, 400)

    def test_entrar_vincula_o_chat_e_sair_desfaz(self):
        self.cadastrar_maria()
        self.client.post("/api/bot/sair/")
        self.assertIsNone(Conta.objects.get(cpf=CPF_MARIA).telegram_chat_id)
        self.assertEqual(self.client.get("/api/bot/conta/").status_code, 403)

        errada = self.client.post("/api/bot/entrar/", {"cpf": CPF_MARIA, "senha": "errada"}, format="json")
        self.assertEqual(errada.status_code, 400)

        self.usar_chat(200)
        response = self.client.post(
            "/api/bot/entrar/", {"cpf": CPF_MARIA, "senha": "senha-maria-123"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Conta.objects.get(cpf=CPF_MARIA).telegram_chat_id, 200)

    def test_cada_chat_fica_vinculado_a_uma_so_conta(self):
        self.cadastrar_maria()
        self.assertEqual(self.entrar_como_gestor().status_code, 200)
        self.assertIsNone(Conta.objects.get(cpf=CPF_MARIA).telegram_chat_id)
        self.assertEqual(self.client.get("/api/bot/conta/").data["perfil"], "Gestor")

    def test_lista_vacinas(self):
        self.cadastrar_maria()
        response = self.client.get("/api/bot/vacinas/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.estoques_disponiveis(), {"Gripe": 0, "Tríplice": 1000})

    def estoques_disponiveis(self):
        vacinas = self.client.get("/api/bot/vacinas/").data
        return {vacina["titulo"]: vacina["estoque_disponivel"] for vacina in vacinas}

    def test_agendamento_reserva_as_doses_e_cancelamento_as_libera(self):
        self.cadastrar_maria()
        self.agendar()
        self.assertEqual(self.estoques_disponiveis()["Tríplice"], 997)

        primeira_dose = Agenda.objects.get(dose=1)
        self.client.post(f"/api/bot/agendas/{primeira_dose.pk}/cancelar/")
        self.assertEqual(self.estoques_disponiveis()["Tríplice"], 1000)

        # A reserva e o cancelamento não alteram a quantidade do lote (RN06).
        self.lote.refresh_from_db()
        self.assertEqual(self.lote.quantidade, 1000)

    def test_recusa_agendamento_sem_estoque_para_todas_as_doses(self):
        self.cadastrar_maria()
        self.lote.quantidade = 2
        self.lote.save()

        response = self.agendar()
        self.assertEqual(response.status_code, 409)
        self.assertIn("Vacina indisponível", response.data["detail"])
        self.assertFalse(Agenda.objects.exists())

    def test_paciente_ve_somente_as_proprias_agendas(self):
        Agenda.objects.create(usuario=self.maria, vacina=self.outra_vacina, data="2026-12-01", hora="08:00", dose=1)
        Agenda.objects.create(usuario=self.joao, vacina=self.outra_vacina, data="2026-12-01", hora="08:00", dose=1)
        self.cadastrar_maria()

        response = self.client.get(f"/api/bot/agendas/?cpf={CPF_JOAO}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([agenda["usuario_nome"] for agenda in response.data], ["Maria"])

    def test_gestor_consulta_qualquer_paciente_pelo_cpf(self):
        Agenda.objects.create(usuario=self.joao, vacina=self.outra_vacina, data="2026-12-01", hora="08:00", dose=1)
        self.entrar_como_gestor()

        self.assertEqual(self.client.get("/api/bot/agendas/").status_code, 400)
        self.assertEqual(self.client.get("/api/bot/agendas/?cpf=12345678909").status_code, 404)
        response = self.client.get(f"/api/bot/agendas/?cpf={CPF_JOAO}")
        self.assertEqual([agenda["usuario_nome"] for agenda in response.data], ["João"])

    def test_filtra_agendas_pela_situacao(self):
        self.cadastrar_maria()
        self.agendar()
        Agenda.objects.filter(dose=1).update(situacao="Realizado", data_situacao="2026-12-10")

        response = self.client.get("/api/bot/agendas/?situacao=Agendado")
        self.assertEqual([agenda["dose"] for agenda in response.data], [2, 3])

    def test_paciente_agenda_todas_as_doses_para_si(self):
        self.cadastrar_maria()
        response = self.agendar(cpf=CPF_JOAO)
        self.assertEqual(response.status_code, 201)
        self.assertEqual([agenda["data"] for agenda in response.data], ["2026-12-10", "2027-02-10", "2027-04-10"])
        self.assertEqual(Agenda.objects.filter(usuario=self.maria).count(), 3)
        self.assertFalse(Agenda.objects.filter(usuario=self.joao).exists())

    def test_gestor_agenda_para_o_paciente_informado(self):
        self.entrar_como_gestor()
        self.assertEqual(self.agendar().status_code, 400)
        self.assertEqual(self.agendar(cpf=CPF_JOAO).status_code, 201)
        self.assertEqual(Agenda.objects.filter(usuario=self.joao).count(), 3)

    def test_recusa_data_e_horario_no_passado(self):
        self.cadastrar_maria()
        for data, hora in [("2026-11-26", "16:00"), ("2026-11-27", "14:59")]:
            with self.subTest(data=data, hora=hora):
                response = self.agendar(data=data, hora=hora)
                self.assertEqual(response.status_code, 400)
                self.assertIn("passado", str(response.data))
        self.assertFalse(Agenda.objects.exists())

        self.assertEqual(self.agendar(data="2026-11-27", hora="15:00").status_code, 201)

    def test_cancelar_cancela_as_doses_agendadas_do_esquema(self):
        self.cadastrar_maria()
        self.agendar()
        Agenda.objects.filter(dose=1).update(situacao="Realizado", data_situacao="2026-12-10")
        gripe = Agenda.objects.create(
            usuario=self.maria, vacina=self.outra_vacina, data="2026-12-01", hora="08:00", dose=1
        )
        segunda_dose = Agenda.objects.get(dose=2, vacina=self.vacina)

        response = self.client.post(f"/api/bot/agendas/{segunda_dose.pk}/cancelar/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([agenda["dose"] for agenda in response.data], [2, 3])

        situacoes = dict(Agenda.objects.filter(vacina=self.vacina).values_list("dose", "situacao"))
        self.assertEqual(situacoes, {1: "Realizado", 2: "Cancelado", 3: "Cancelado"})
        self.assertEqual(Agenda.objects.get(dose=3, vacina=self.vacina).data_situacao, timezone.localdate())
        gripe.refresh_from_db()
        self.assertEqual(gripe.situacao, "Agendado")

    def test_cancelar_exige_agenda_agendado(self):
        self.cadastrar_maria()
        self.agendar()
        realizada = Agenda.objects.get(dose=1)
        realizada.situacao, realizada.data_situacao = "Realizado", date(2026, 12, 10)
        realizada.save()

        response = self.client.post(f"/api/bot/agendas/{realizada.pk}/cancelar/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Agenda.objects.filter(situacao="Agendado").count(), 2)

    def test_paciente_nao_cancela_agenda_de_outro_paciente(self):
        agenda_joao = Agenda.objects.create(
            usuario=self.joao, vacina=self.outra_vacina, data="2026-12-01", hora="08:00", dose=1
        )
        self.cadastrar_maria()
        self.assertEqual(self.client.post(f"/api/bot/agendas/{agenda_joao.pk}/cancelar/").status_code, 404)

        self.entrar_como_gestor()
        self.assertEqual(self.client.post(f"/api/bot/agendas/{agenda_joao.pk}/cancelar/").status_code, 200)
        agenda_joao.refresh_from_db()
        self.assertEqual(agenda_joao.situacao, "Cancelado")
