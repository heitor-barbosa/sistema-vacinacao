import threading
from datetime import date, time, timedelta
from unittest import skipUnless
from unittest.mock import patch

from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from contas.models import Conta
from usuarios.models import Alergia, Usuario
from .models import Agenda, Lote, Vacina
from .services import VacinaIndisponivel, criar_agendas


def criar_usuario(nome="Maria"):
    return Usuario.objects.create(
        nome=nome, data_nascimento=date(2000, 5, 20), sexo="F",
        logradouro="Rua A", numero=10, setor="Centro", cidade="Goiânia", uf="GO",
    )


def autenticar_operador(teste):
    # A API exige login do operador; os testes das regras não dependem do perfil usado.
    operador = Conta.objects.create_user(
        "52998224725", "Operador", "senha-operador-123", Conta.Perfil.GESTOR,
    )
    teste.client.force_authenticate(operador)


def ignorar_cancelamento_por_horario(teste):
    # Estes testes usam horários fixos (09:30) e datas já passadas; o cancelamento por não
    # comparecimento (RN21) é testado à parte, em CancelamentoSemComparecimentoTests.
    tolerancia = patch("vacinacao.services.TOLERANCIA_COMPARECIMENTO", timedelta(days=365 * 100))
    tolerancia.start()
    teste.addCleanup(tolerancia.stop)


class VacinacaoAPITests(APITestCase):
    def setUp(self):
        # A API exige login do operador; estes testes tratam das regras de cada recurso.
        autenticar_operador(self)
        ignorar_cancelamento_por_horario(self)
        self.usuario = Usuario.objects.create(
            nome="Maria", data_nascimento=date(2000, 5, 20), sexo="F",
            logradouro="Rua A", numero=10, setor="Centro", cidade="Goiânia", uf="GO",
        )
        self.vacina = Vacina.objects.create(titulo="Vacina de teste", doses=1)
        # Com a reserva de estoque (#12), agendar exige doses disponíveis em lotes válidos.
        Lote.objects.create(
            vacina=self.vacina, numero="L-TESTE", fabricante="Fabricante A",
            validade=date(9999, 12, 31), quantidade=1000,
        )
        self.dados = {
            "usuario": self.usuario.pk, "vacina": self.vacina.pk,
            "data": "2026-11-02", "hora": "09:30:00", "observacoes": "Primeira visita",
        }

    def agendar(self, **dados):
        return self.client.post("/api/agendas/", {**self.dados, **dados}, format="json")

    def test_vacina_inclusao_consulta_listagem_e_exclusao(self):
        response = self.client.post("/api/vacinas/", {
            "titulo": "Vacina A", "descricao": "Descrição", "doses": 3,
            "periodicidade": 3, "intervalo": 2,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        url = f"/api/vacinas/{response.data['id']}/"
        self.assertEqual(self.client.get(url).data["doses"], 3)
        self.assertEqual(len(self.client.get("/api/vacinas/").data), 2)
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_listagem_calcula_estoque_sem_consultas_por_vacina(self):
        self.agendar()
        self.agendar()
        Lote.objects.create(vacina=self.vacina, numero="L-2", fabricante="B",
                            validade=date(9999, 12, 31), quantidade=5)
        Vacina.objects.create(titulo="Outra", doses=1)
        # Uma atualização de faltas (RN21) e uma consulta para todas as vacinas.
        with self.assertNumQueries(2):
            resposta = self.client.get("/api/vacinas/")
        outra, vacina = resposta.data
        self.assertEqual(outra["estoque_disponivel"], 0)
        self.assertEqual(vacina["estoque_lotes"], 1005)
        self.assertEqual(vacina["doses_reservadas"], 2)
        self.assertEqual(vacina["estoque_disponivel"], 1003)

    def test_vacina_dose_unica_dispensa_intervalo_e_periodicidade(self):
        response = self.client.post("/api/vacinas/", {"titulo": "Única", "doses": 1}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.data["intervalo"])
        self.assertIsNone(response.data["periodicidade"])

    def test_rejeita_configuracoes_invalidas_de_vacina(self):
        for dados in [
            {}, {"doses": 0}, {"doses": -1}, {"doses": 1.5},
            {"doses": 2}, {"doses": 2, "periodicidade": 1},
            {"doses": 2, "periodicidade": 9, "intervalo": 1},
            {"doses": 2, "periodicidade": 1, "intervalo": 0},
            {"doses": 2, "periodicidade": None, "intervalo": None},
        ]:
            with self.subTest(dados=dados):
                response = self.client.post("/api/vacinas/", {"titulo": "Inválida", **dados}, format="json")
                self.assertEqual(response.status_code, 400)
        self.assertEqual(Vacina.objects.count(), 1)

    def test_agenda_unica_ja_exibe_paciente_vacina_e_situacao_inicial(self):
        response = self.agendar(situacao="Realizado", data_situacao="2020-01-01", dose=100)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data), 1)
        agenda = response.data[0]
        self.assertEqual(agenda["dose"], 1)
        self.assertEqual(agenda["situacao"], "Agendado")
        self.assertIsNone(agenda["data_situacao"])
        self.assertEqual(agenda["usuario_nome"], self.usuario.nome)
        self.assertEqual(agenda["vacina_titulo"], self.vacina.titulo)
        self.assertEqual(agenda["observacoes"], "Primeira visita")
        url = f"/api/agendas/{agenda['id']}/"
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(len(self.client.get("/api/agendas/").data), 1)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Agenda.objects.exists())

    def test_gera_doses_em_dias_semanas_meses_e_anos(self):
        casos = [
            (1, 2, "2026-01-10", ["2026-01-10", "2026-01-12", "2026-01-14"]),
            (2, 2, "2026-01-10", ["2026-01-10", "2026-01-24", "2026-02-07"]),
            (3, 1, "2028-01-31", ["2028-01-31", "2028-02-29", "2028-03-31"]),
            (4, 1, "2028-02-29", ["2028-02-29", "2029-02-28", "2030-02-28"]),
        ]
        for periodicidade, intervalo, inicio, esperadas in casos:
            with self.subTest(periodicidade=periodicidade):
                self.vacina.doses = 3
                self.vacina.periodicidade = periodicidade
                self.vacina.intervalo = intervalo
                self.vacina.save()
                response = self.agendar(data=inicio)
                self.assertEqual(response.status_code, 201)
                self.assertEqual([a["data"] for a in response.data], esperadas)
                self.assertEqual([a["dose"] for a in response.data], [1, 2, 3])
                self.assertTrue(all(a["hora"] == "09:30:00" for a in response.data))

    def test_exemplo_do_enunciado_cinco_doses_a_cada_tres_anos(self):
        self.vacina.doses = 5
        self.vacina.periodicidade = 4
        self.vacina.intervalo = 3
        self.vacina.save()
        response = self.agendar(data="2026-05-10")
        self.assertEqual(response.status_code, 201)
        self.assertEqual([a["data"] for a in response.data], [
            "2026-05-10", "2029-05-10", "2032-05-10", "2035-05-10", "2038-05-10",
        ])

    def test_falha_em_uma_dose_desfaz_toda_a_criacao(self):
        self.vacina.doses = 2
        self.vacina.periodicidade = 4
        self.vacina.intervalo = 1
        self.vacina.save()
        response = self.agendar(data="9999-12-31")
        self.assertEqual(response.status_code, 400)
        self.assertIn("data", response.data)
        self.assertFalse(Agenda.objects.exists())

    def test_baixa_preenche_data_atual_e_ignora_data_enviada(self):
        for situacao in ["Realizado", "Cancelado"]:
            with self.subTest(situacao=situacao):
                agenda_id = self.agendar().data[0]["id"]
                with patch("vacinacao.services.timezone.localdate", return_value=date(2027, 3, 5)):
                    response = self.client.post(f"/api/agendas/{agenda_id}/baixa/", {
                        "situacao": situacao, "data_situacao": "2000-01-01",
                    }, format="json")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["situacao"], situacao)
                self.assertEqual(response.data["data_situacao"], "2027-03-05")
                agenda = Agenda.objects.get(pk=agenda_id)
                self.assertEqual(agenda.situacao, situacao)
                self.assertEqual(agenda.data_situacao, date(2027, 3, 5))

    def test_baixa_rejeita_agendado_ou_situacao_invalida(self):
        agenda_id = self.agendar().data[0]["id"]
        for dados in [{}, {"situacao": "Agendado"}, {"situacao": "Outro"}]:
            response = self.client.post(f"/api/agendas/{agenda_id}/baixa/", dados, format="json")
            self.assertEqual(response.status_code, 400)
        agenda = Agenda.objects.get(pk=agenda_id)
        self.assertEqual(agenda.situacao, "Agendado")
        self.assertIsNone(agenda.data_situacao)

    def test_hoje_exclui_outros_dias_e_ordena_por_situacao(self):
        hoje = timezone.localdate()
        for situacao in ["Cancelado", "Realizado", "Agendado"]:
            agenda_id = self.agendar(data=hoje.isoformat()).data[0]["id"]
            if situacao != "Agendado":
                self.client.post(f"/api/agendas/{agenda_id}/baixa/", {"situacao": situacao}, format="json")
        self.agendar(data=(hoje + timedelta(days=1)).isoformat())
        response = self.client.get("/api/agendas/hoje/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([a["situacao"] for a in response.data], ["Agendado", "Realizado", "Cancelado"])
        self.assertTrue(all(a["data"] == hoje.isoformat() for a in response.data))

    def test_filtra_situacao_data_e_usuario(self):
        agendada = self.agendar().data[0]
        realizada = self.agendar().data[0]
        cancelada = self.agendar(data="2026-11-03").data[0]
        self.client.post(f"/api/agendas/{realizada['id']}/baixa/", {"situacao": "Realizado"}, format="json")
        self.client.post(f"/api/agendas/{cancelada['id']}/baixa/", {"situacao": "Cancelado"}, format="json")
        for situacao, agenda_id in [
            ("Agendado", agendada["id"]), ("Realizado", realizada["id"]), ("Cancelado", cancelada["id"]),
        ]:
            response = self.client.get("/api/agendas/", {"situacao": situacao})
            self.assertEqual([a["id"] for a in response.data], [agenda_id])
        response = self.client.get("/api/agendas/", {
            "data": "2026-11-02", "usuario": self.usuario.pk, "situacao": "Realizado",
        })
        self.assertEqual([a["id"] for a in response.data], [realizada["id"]])
        self.assertEqual(self.client.get("/api/agendas/", {"usuario": 999}).data, [])

    def test_filtros_invalidos_retornam_400(self):
        for filtros in [{"data": "erro"}, {"situacao": "Outra"}, {"usuario": "abc"}, {"usuario": 0}]:
            response = self.client.get("/api/agendas/", filtros)
            self.assertEqual(response.status_code, 400)

    def test_agendamentos_do_usuario_nao_exibem_outros_pacientes(self):
        minha_agenda = self.agendar().data[0]
        outro = Usuario.objects.create(
            nome="João", data_nascimento=date(1990, 1, 1), sexo="M", logradouro="Rua B",
            numero=20, setor="Centro", cidade="Goiânia", uf="GO",
        )
        self.agendar(usuario=outro.pk)
        response = self.client.get("/api/agendas/", {"usuario": self.usuario.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([a["id"] for a in response.data], [minha_agenda["id"]])
        for campo in ["data", "situacao", "vacina", "dose"]:
            self.assertIn(campo, response.data[0])

    def test_excluir_usuario_apaga_agendas_e_preserva_vacina_e_alergia(self):
        alergia = Alergia.objects.create(nome="Ovo")
        self.usuario.alergias.add(alergia)
        self.agendar()
        response = self.client.delete(f"/api/usuarios/{self.usuario.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Agenda.objects.exists())
        self.assertTrue(Vacina.objects.filter(pk=self.vacina.pk).exists())
        self.assertTrue(Alergia.objects.filter(pk=alergia.pk).exists())

    def test_excluir_vacina_apaga_agendas_e_preserva_usuario(self):
        self.agendar()
        response = self.client.delete(f"/api/vacinas/{self.vacina.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Agenda.objects.exists())
        self.assertTrue(Usuario.objects.filter(pk=self.usuario.pk).exists())

    def test_rejeita_referencias_datas_e_horarios_invalidos(self):
        for dados in [
            {"usuario": 999}, {"vacina": 999}, {"data": "2026-02-30"},
            {"hora": "25:00"}, {"observacoes": "x" * 201},
        ]:
            response = self.agendar(**dados)
            self.assertEqual(response.status_code, 400)
        self.assertFalse(Agenda.objects.exists())

    def test_alteracao_opcional_nao_esta_habilitada(self):
        response = self.client.patch(f"/api/vacinas/{self.vacina.pk}/", {"doses": 2}, format="json")
        self.assertEqual(response.status_code, 405)

    @override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:5173"])
    def test_cors_permite_apenas_origem_configurada(self):
        response = self.client.get("/api/vacinas/", HTTP_ORIGIN="http://localhost:5173")
        self.assertEqual(response["Access-Control-Allow-Origin"], "http://localhost:5173")
        response = self.client.get("/api/vacinas/", HTTP_ORIGIN="https://outra-origem.example")
        self.assertNotIn("Access-Control-Allow-Origin", response)

    def test_consulta_do_dia_nao_permite_criacao(self):
        response = self.client.post("/api/agendas/hoje/", self.dados, format="json")
        self.assertEqual(response.status_code, 405)
        self.assertFalse(Agenda.objects.exists())

    def test_rota_de_baixa_exige_post_e_agenda_existente(self):
        agenda_id = self.agendar().data[0]["id"]
        url = f"/api/agendas/{agenda_id}/baixa/"
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post("/api/agendas/999/baixa/", {"situacao": "Realizado"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_consultas_e_exclusoes_inexistentes_retornam_404(self):
        for url in ["/api/agendas/999/", "/api/vacinas/999/", "/api/usuarios/999/", "/api/alergias/999/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.delete(url).status_code, 404)


class LoteAPITests(APITestCase):
    def setUp(self):
        # A API exige login do operador; estes testes tratam das regras de cada recurso.
        autenticar_operador(self)
        self.vacina = Vacina.objects.create(titulo="Vacina de teste", doses=1)
        self.hoje = timezone.localdate()
        self.dados = {
            "vacina": self.vacina.pk, "numero": "L001", "fabricante": "Fabricante A",
            "validade": (self.hoje + timedelta(days=90)).isoformat(), "quantidade": 100,
        }

    def cadastrar(self, **dados):
        return self.client.post("/api/lotes/", {**self.dados, **dados}, format="json")

    def criar_agenda_realizada(self, lote):
        usuario = Usuario.objects.create(
            nome="Maria", data_nascimento=date(2000, 5, 20), sexo="F",
            logradouro="Rua A", numero=10, setor="Centro", cidade="Goiânia", uf="GO",
        )
        return Agenda.objects.create(
            usuario=usuario, vacina=self.vacina, data=self.hoje, hora="09:30", dose=1,
            situacao="Realizado", data_situacao=self.hoje, lote=lote,
        )

    def test_lote_inclusao_consulta_listagem_e_exclusao(self):
        response = self.cadastrar()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["vacina_titulo"], self.vacina.titulo)
        self.assertEqual(response.data["quantidade"], 100)
        url = f"/api/lotes/{response.data['id']}/"
        self.assertEqual(self.client.get(url).data["numero"], "L001")
        self.assertEqual(len(self.client.get("/api/lotes/").data), 1)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Lote.objects.exists())

    def test_listagem_ordena_por_validade_e_filtra_por_vacina(self):
        outra_vacina = Vacina.objects.create(titulo="Outra vacina", doses=1)
        tardio = self.cadastrar(numero="TARDIO", validade=(self.hoje + timedelta(days=200)).isoformat()).data
        proximo = self.cadastrar(numero="PROXIMO", validade=(self.hoje + timedelta(days=10)).isoformat()).data
        outro = self.cadastrar(vacina=outra_vacina.pk).data
        response = self.client.get("/api/lotes/")
        self.assertEqual([lote["id"] for lote in response.data], [proximo["id"], outro["id"], tardio["id"]])
        response = self.client.get("/api/lotes/", {"vacina": self.vacina.pk})
        self.assertEqual([lote["id"] for lote in response.data], [proximo["id"], tardio["id"]])
        self.assertEqual(self.client.get("/api/lotes/", {"vacina": 999}).data, [])

    def test_filtros_invalidos_de_lote_retornam_400(self):
        for filtros in [{"vacina": "abc"}, {"vacina": 0}]:
            with self.subTest(filtros=filtros):
                self.assertEqual(self.client.get("/api/lotes/", filtros).status_code, 400)

    def test_rejeita_dados_invalidos_de_lote(self):
        for dados in [
            {"vacina": 999}, {"numero": ""}, {"numero": "x" * 31}, {"fabricante": ""},
            {"fabricante": "x" * 61}, {"validade": "2026-02-30"}, {"quantidade": -1},
            {"quantidade": 1.5}, {"quantidade": None},
        ]:
            with self.subTest(dados=dados):
                self.assertEqual(self.cadastrar(**dados).status_code, 400)
        self.assertFalse(Lote.objects.exists())

    def test_numero_do_lote_e_unico_por_vacina(self):
        self.assertEqual(self.cadastrar().status_code, 201)
        response = self.cadastrar()
        self.assertEqual(response.status_code, 400)
        self.assertIn("Já existe um lote com este número para a vacina.", str(response.data))
        outra_vacina = Vacina.objects.create(titulo="Outra vacina", doses=1)
        self.assertEqual(self.cadastrar(vacina=outra_vacina.pk).status_code, 201)
        self.assertEqual(Lote.objects.count(), 2)

    def test_restricoes_do_banco_protegem_quantidade_e_numero(self):
        validade = self.hoje + timedelta(days=90)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Lote.objects.create(vacina=self.vacina, numero="L1", fabricante="A", validade=validade, quantidade=-1)
        Lote.objects.create(vacina=self.vacina, numero="L2", fabricante="A", validade=validade, quantidade=0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Lote.objects.create(vacina=self.vacina, numero="L2", fabricante="B", validade=validade, quantidade=5)
        self.assertEqual(Lote.objects.count(), 1)

    def test_classifica_a_validade_do_lote(self):
        casos = [
            (-1, "Vencido"), (0, "Vence em breve"), (30, "Vence em breve"), (31, "Valido"),
        ]
        for dias, situacao in casos:
            with self.subTest(dias=dias):
                validade = (self.hoje + timedelta(days=dias)).isoformat()
                response = self.cadastrar(numero=f"L{dias}", validade=validade)
                self.assertEqual(response.data["situacao_validade"], situacao)

    def test_nao_exclui_lote_utilizado_em_aplicacao(self):
        lote = Lote.objects.get(pk=self.cadastrar().data["id"])
        agenda = self.criar_agenda_realizada(lote)
        response = self.client.delete(f"/api/lotes/{lote.pk}/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.data)
        self.assertTrue(Lote.objects.filter(pk=lote.pk).exists())
        self.assertEqual(Agenda.objects.get(pk=agenda.pk).lote, lote)

    def test_excluir_vacina_apaga_lotes_e_agendas_mesmo_com_lote_utilizado(self):
        lote = Lote.objects.get(pk=self.cadastrar().data["id"])
        self.criar_agenda_realizada(lote)
        response = self.client.delete(f"/api/vacinas/{self.vacina.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Lote.objects.exists())
        self.assertFalse(Agenda.objects.exists())

    def test_alteracao_de_lote_nao_esta_habilitada(self):
        url = f"/api/lotes/{self.cadastrar().data['id']}/"
        self.assertEqual(self.client.patch(url, {"quantidade": 5}, format="json").status_code, 405)
        self.assertEqual(self.client.put(url, self.dados, format="json").status_code, 405)

    def test_consulta_e_exclusao_de_lote_inexistente_retornam_404(self):
        self.assertEqual(self.client.get("/api/lotes/999/").status_code, 404)
        self.assertEqual(self.client.delete("/api/lotes/999/").status_code, 404)


class EstoqueAgendamentoTests(APITestCase):
    def setUp(self):
        # A API exige login do operador; estes testes tratam das regras de cada recurso.
        autenticar_operador(self)
        self.usuario = criar_usuario()
        self.vacina = Vacina.objects.create(titulo="Vacina de teste", doses=1)
        self.hoje = timezone.localdate()
        self.inicio = self.hoje + timedelta(days=10)

    def criar_lote(self, quantidade, validade=None, numero="L001"):
        validade = validade or self.hoje + timedelta(days=365)
        return Lote.objects.create(
            vacina=self.vacina, numero=numero, fabricante="Fabricante A",
            validade=validade, quantidade=quantidade,
        )

    def agendar(self, data=None):
        return self.client.post("/api/agendas/", {
            "usuario": self.usuario.pk, "vacina": self.vacina.pk,
            "data": (data or self.inicio).isoformat(), "hora": "09:30:00",
        }, format="json")

    def usar_tres_doses(self):
        self.vacina.doses = 3
        self.vacina.periodicidade = Vacina.Periodicidade.MESES
        self.vacina.intervalo = 1
        self.vacina.save()

    def test_reserva_todas_as_doses_sem_alterar_a_quantidade_dos_lotes(self):
        self.usar_tres_doses()
        lote = self.criar_lote(quantidade=3)
        response = self.agendar()
        self.assertEqual(response.status_code, 201)
        self.assertEqual([a["dose"] for a in response.data], [1, 2, 3])
        lote.refresh_from_db()
        self.assertEqual(lote.quantidade, 3)
        vacina = self.client.get(f"/api/vacinas/{self.vacina.pk}/").data
        self.assertEqual(vacina["estoque_lotes"], 3)
        self.assertEqual(vacina["doses_reservadas"], 3)
        self.assertEqual(vacina["estoque_disponivel"], 0)

    def test_recusa_sem_estoque_para_todas_as_doses_sem_agendas_parciais(self):
        self.usar_tres_doses()
        self.criar_lote(quantidade=2)
        response = self.agendar()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.data["detail"],
            "Vacina indisponível: não há doses suficientes da vacina Vacina de teste em estoque. "
            "O agendamento não foi realizado.",
        )
        self.assertFalse(Agenda.objects.exists())

    def test_recusa_vacina_sem_lotes(self):
        self.assertEqual(self.agendar().status_code, 409)
        self.assertFalse(Agenda.objects.exists())

    def test_desconta_as_reservas_existentes(self):
        self.criar_lote(quantidade=1)
        self.assertEqual(self.agendar().status_code, 201)
        self.assertEqual(self.agendar().status_code, 409)
        self.assertEqual(Agenda.objects.count(), 1)

    def test_considera_os_lotes_validos_somente_na_data_da_primeira_dose(self):
        self.usar_tres_doses()
        self.criar_lote(quantidade=3, validade=self.inicio - timedelta(days=1), numero="VENCIDO")
        self.assertEqual(self.agendar().status_code, 409)
        # A validade vale até o próprio dia. As doses seguintes não são conferidas com a validade (D24).
        self.criar_lote(quantidade=3, validade=self.inicio, numero="NO-DIA")
        response = self.agendar()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data), 3)

    def test_cancelar_ou_excluir_agenda_agendada_libera_a_reserva(self):
        self.criar_lote(quantidade=1)
        agenda_id = self.agendar().data[0]["id"]
        self.client.post(f"/api/agendas/{agenda_id}/baixa/", {"situacao": "Cancelado"}, format="json")
        response = self.agendar()
        self.assertEqual(response.status_code, 201)
        self.client.delete(f"/api/agendas/{response.data[0]['id']}/")
        self.assertEqual(self.agendar().status_code, 201)

    def test_vacina_informa_o_estoque_sem_disponivel_negativo(self):
        self.criar_lote(quantidade=2)
        self.criar_lote(quantidade=5, validade=self.hoje - timedelta(days=1), numero="VENCIDO")
        self.agendar()
        self.agendar()
        # Reserva feita antes de um lote vencer: as reservas passam do estoque em lotes (RN04).
        Agenda.objects.create(usuario=self.usuario, vacina=self.vacina, data=self.inicio, hora="09:30", dose=1)
        vacina = self.client.get("/api/vacinas/").data[0]
        self.assertEqual(vacina["estoque_lotes"], 2)
        self.assertEqual(vacina["doses_reservadas"], 3)
        self.assertEqual(vacina["estoque_disponivel"], 0)

    def test_campos_de_estoque_da_vacina_sao_somente_leitura(self):
        response = self.client.post("/api/vacinas/", {
            "titulo": "Nova", "doses": 1, "estoque_lotes": 50, "estoque_disponivel": 50,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["estoque_lotes"], 0)
        self.assertEqual(response.data["doses_reservadas"], 0)
        self.assertEqual(response.data["estoque_disponivel"], 0)


class BaixaEstoqueTests(APITestCase):
    def setUp(self):
        # A API exige login do operador; estes testes tratam das regras de cada recurso.
        autenticar_operador(self)
        ignorar_cancelamento_por_horario(self)
        self.usuario = criar_usuario()
        self.vacina = Vacina.objects.create(titulo="Vacina de teste", doses=1)
        self.hoje = timezone.localdate()

    def criar_lote(self, numero, quantidade=5, dias_validade=365):
        return Lote.objects.create(
            vacina=self.vacina, numero=numero, fabricante="Fabricante A",
            validade=self.hoje + timedelta(days=dias_validade), quantidade=quantidade,
        )

    def criar_agenda(self):
        # Criada direto no banco para testar a baixa mesmo quando os lotes venceram depois da reserva.
        return Agenda.objects.create(usuario=self.usuario, vacina=self.vacina, data=self.hoje, hora="09:30", dose=1)

    def dar_baixa(self, agenda, situacao):
        return self.client.post(f"/api/agendas/{agenda.pk}/baixa/", {"situacao": situacao}, format="json")

    def test_realizado_desconta_o_lote_valido_que_vence_primeiro(self):
        self.criar_lote("TARDIO", dias_validade=200)
        no_dia = self.criar_lote("NO-DIA", dias_validade=0)
        self.criar_lote("VENCIDO", dias_validade=-1)
        self.criar_lote("ZERADO", quantidade=0, dias_validade=0)
        agenda = self.criar_agenda()
        disponivel_antes = self.client.get(f"/api/vacinas/{self.vacina.pk}/").data["estoque_disponivel"]

        response = self.dar_baixa(agenda, "Realizado")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["lote"], no_dia.pk)
        self.assertEqual(response.data["lote_numero"], "NO-DIA")
        self.assertEqual(response.data["lote_validade"], self.hoje.isoformat())
        quantidades = {lote.numero: lote.quantidade for lote in Lote.objects.all()}
        self.assertEqual(quantidades, {"TARDIO": 5, "NO-DIA": 4, "VENCIDO": 5, "ZERADO": 0})
        # A reserva vira consumo: o estoque disponível não muda (RN06).
        disponivel_depois = self.client.get(f"/api/vacinas/{self.vacina.pk}/").data["estoque_disponivel"]
        self.assertEqual(disponivel_depois, disponivel_antes)

    def test_realizado_sem_lote_valido_e_recusado_e_agenda_continua_agendada(self):
        self.criar_lote("VENCIDO", dias_validade=-1)
        self.criar_lote("ZERADO", quantidade=0)
        agenda = self.criar_agenda()

        response = self.dar_baixa(agenda, "Realizado")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["detail"],
            "Não há lote válido da vacina Vacina de teste em estoque. A aplicação não foi registrada.",
        )
        agenda.refresh_from_db()
        self.assertEqual(agenda.situacao, "Agendado")
        self.assertIsNone(agenda.data_situacao)
        self.assertIsNone(agenda.lote)
        self.assertEqual(Lote.objects.get(numero="VENCIDO").quantidade, 5)

    def test_cancelado_nao_altera_os_lotes(self):
        self.criar_lote("L001")
        agenda = self.criar_agenda()
        response = self.dar_baixa(agenda, "Cancelado")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["lote"])
        self.assertIsNone(response.data["lote_numero"])
        self.assertEqual(Lote.objects.get().quantidade, 5)

    def test_nova_baixa_e_recusada_e_nao_desconta_de_novo(self):
        self.criar_lote("L001")
        realizada = self.criar_agenda()
        cancelada = self.criar_agenda()
        self.dar_baixa(realizada, "Realizado")
        self.dar_baixa(cancelada, "Cancelado")
        for agenda, situacao in [
            (realizada, "Realizado"), (realizada, "Cancelado"), (cancelada, "Realizado"), (cancelada, "Cancelado"),
        ]:
            with self.subTest(agenda=agenda.pk, situacao=situacao):
                response = self.dar_baixa(agenda, situacao)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.data["detail"], "Somente agendas com situação Agendado podem receber baixa.",
                )
        self.assertEqual(Lote.objects.get().quantidade, 4)
        self.assertEqual(Agenda.objects.get(pk=realizada.pk).situacao, "Realizado")
        self.assertEqual(Agenda.objects.get(pk=cancelada.pk).situacao, "Cancelado")

    def test_excluir_agenda_realizada_nao_devolve_a_dose(self):
        lote = self.criar_lote("L001")
        agenda = self.criar_agenda()
        self.dar_baixa(agenda, "Realizado")
        self.assertEqual(self.client.delete(f"/api/agendas/{agenda.pk}/").status_code, 204)
        lote.refresh_from_db()
        self.assertEqual(lote.quantidade, 4)

    def test_consultas_de_agenda_informam_o_lote_utilizado(self):
        self.criar_lote("L001")
        agenda = self.criar_agenda()
        self.dar_baixa(agenda, "Realizado")
        for url in [f"/api/agendas/{agenda.pk}/", "/api/agendas/", "/api/agendas/hoje/"]:
            with self.subTest(url=url):
                response = self.client.get(url)
                dados = response.data if url.endswith(f"{agenda.pk}/") else response.data[0]
                self.assertEqual(dados["lote_numero"], "L001")
                self.assertEqual(dados["lote_validade"], (self.hoje + timedelta(days=365)).isoformat())

    def test_lote_nao_e_aceito_no_agendamento(self):
        lote = self.criar_lote("L001")
        response = self.client.post("/api/agendas/", {
            "usuario": self.usuario.pk, "vacina": self.vacina.pk, "data": self.hoje.isoformat(),
            "hora": "09:30:00", "lote": lote.pk,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.data[0]["lote"])


class AcessoDoPacienteTests(APITestCase):
    def setUp(self):
        ignorar_cancelamento_por_horario(self)
        self.maria = criar_usuario()
        self.joao = criar_usuario("João")
        vacina = Vacina.objects.create(titulo="Vacina de teste", doses=1)
        hoje = timezone.localdate()
        self.agendada = Agenda.objects.create(usuario=self.maria, vacina=vacina, data=hoje, hora=time(9), dose=1)
        self.tomada = Agenda.objects.create(
            usuario=self.maria, vacina=vacina, data=hoje, hora=time(9), dose=1,
            situacao=Agenda.Situacao.REALIZADO, data_situacao=hoje,
        )
        self.agenda_do_joao = Agenda.objects.create(
            usuario=self.joao, vacina=vacina, data=hoje, hora=time(9), dose=1,
        )
        conta = Conta.objects.create_user(
            "52998224725", "Maria", "senha-paciente-123", Conta.Perfil.PACIENTE, usuario=self.maria,
        )
        self.client.force_authenticate(conta)

    def test_paciente_ve_somente_as_proprias_agendas(self):
        # O filtro por outro paciente é ignorado.
        for url in ["/api/agendas/minhas/", f"/api/agendas/minhas/?usuario={self.joao.pk}"]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual([agenda["id"] for agenda in response.data], [self.agendada.pk, self.tomada.pk])
                self.assertNotIn("observacoes", response.data[0])

    def test_paciente_nao_acessa_o_restante_da_api(self):
        agenda = f"/api/agendas/{self.agendada.pk}/"
        listas = ["usuarios", "alergias", "vacinas", "lotes", "agendas"]
        requisicoes = [("get", f"/api/{lista}/") for lista in listas]
        requisicoes += [("post", f"/api/{lista}/") for lista in listas]
        requisicoes += [
            ("get", "/api/agendas/hoje/"), ("get", agenda), ("delete", agenda), ("post", f"{agenda}baixa/"),
            ("get", f"/api/usuarios/{self.maria.pk}/"), ("post", "/api/contas/gestores/"),
            ("post", "/api/agendas/minhas/"),
        ]
        for metodo, url in requisicoes:
            with self.subTest(metodo=metodo, url=url):
                esperado = 405 if url == "/api/agendas/minhas/" else 403
                self.assertEqual(getattr(self.client, metodo)(url).status_code, esperado)

    def test_minhas_agendas_e_exclusiva_do_paciente(self):
        operador = Conta.objects.create_user("11144477735", "Operador", "senha-operador-123", Conta.Perfil.GESTOR)
        self.client.force_authenticate(operador)
        self.assertEqual(self.client.get("/api/agendas/minhas/").status_code, 403)


class CancelamentoSemComparecimentoTests(APITestCase):
    def setUp(self):
        # A API exige login do operador; estes testes tratam das regras de cada recurso.
        autenticar_operador(self)
        self.usuario = criar_usuario()
        self.vacina = Vacina.objects.create(titulo="Vacina de teste", doses=1)
        self.agora = timezone.localtime()
        Lote.objects.create(
            vacina=self.vacina, numero="L001", fabricante="Fabricante A",
            validade=self.agora.date() + timedelta(days=365), quantidade=1,
        )

    def criar_agenda(self, minutos_atras):
        horario = self.agora - timedelta(minutes=minutos_atras)
        return Agenda.objects.create(
            usuario=self.usuario, vacina=self.vacina, data=horario.date(), hora=horario.time(), dose=1,
        )

    def test_cancela_apos_30_minutos_do_horario_com_a_data_do_agendamento(self):
        agenda = self.criar_agenda(minutos_atras=31)
        response = self.client.get(f"/api/agendas/{agenda.pk}/")
        self.assertEqual(response.data["situacao"], "Cancelado")
        self.assertEqual(response.data["data_situacao"], agenda.data.isoformat())

    def test_mantem_agendado_dentro_da_tolerancia(self):
        agenda = self.criar_agenda(minutos_atras=29)
        response = self.client.get("/api/agendas/")
        self.assertEqual(response.data[0]["id"], agenda.pk)
        self.assertEqual(response.data[0]["situacao"], "Agendado")

    def test_cancela_agendas_de_dias_anteriores(self):
        agenda = self.criar_agenda(minutos_atras=60 * 24 * 3)
        self.client.get("/api/agendas/")
        agenda.refresh_from_db()
        self.assertEqual(agenda.situacao, Agenda.Situacao.CANCELADO)

    def test_libera_a_reserva_no_estoque(self):
        self.criar_agenda(minutos_atras=31)
        response = self.client.get(f"/api/vacinas/{self.vacina.pk}/")
        self.assertEqual(response.data["doses_reservadas"], 0)
        self.assertEqual(response.data["estoque_disponivel"], 1)

    def test_baixa_apos_a_tolerancia_e_recusada_sem_consumir_lote(self):
        agenda = self.criar_agenda(minutos_atras=31)
        response = self.client.post(f"/api/agendas/{agenda.pk}/baixa/", {"situacao": "Realizado"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Lote.objects.get().quantidade, 1)

    def test_nao_altera_agendas_realizadas(self):
        agenda = self.criar_agenda(minutos_atras=60)
        agenda.situacao = Agenda.Situacao.REALIZADO
        agenda.data_situacao = self.agora.date()
        agenda.save()
        self.client.get("/api/agendas/")
        agenda.refresh_from_db()
        self.assertEqual(agenda.situacao, Agenda.Situacao.REALIZADO)


@skipUnless(connection.vendor == "postgresql", "O SQLite não tem bloqueio de linhas; o teste roda no PostgreSQL do CI.")
class AgendamentoSimultaneoTests(TransactionTestCase):
    def test_agendamento_simultaneo_espera_o_bloqueio_e_respeita_o_saldo(self):
        usuario = criar_usuario()
        vacina = Vacina.objects.create(titulo="Vacina de teste", doses=1)
        Lote.objects.create(vacina=vacina, numero="L001", fabricante="A", validade=date(2099, 12, 31), quantidade=1)
        dados = {"usuario": usuario, "vacina": vacina, "data": date(2099, 1, 10), "hora": time(9, 30)}
        resultado = {}

        def agendar_em_outra_conexao():
            try:
                criar_agendas(**dados)
                resultado["situacao"] = "criado"
            except VacinaIndisponivel:
                resultado["situacao"] = "recusado"
            finally:
                connection.close()

        # O primeiro agendamento reserva a única dose e mantém os lotes bloqueados até o commit.
        with transaction.atomic():
            criar_agendas(**dados)
            outro = threading.Thread(target=agendar_em_outra_conexao)
            outro.start()
            outro.join(timeout=1)
            self.assertTrue(outro.is_alive(), "O segundo agendamento deveria esperar o bloqueio dos lotes.")

        outro.join(timeout=10)
        self.assertEqual(resultado.get("situacao"), "recusado")
        self.assertEqual(Agenda.objects.count(), 1)
