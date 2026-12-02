import json
import unittest
from unittest.mock import patch

import httpx

import api
import bot
from formatacao import (
    esquemas_agendados,
    formatar_agenda,
    formatar_agendas,
    formatar_cpf,
    ler_data,
    ler_hora,
    limpar_cpf,
    texto_botao_vacina,
    vacina_disponivel,
)

# Cliente HTTP real, guardado antes de qualquer substituição nos testes.
CLIENTE_HTTP = httpx.AsyncClient


def agenda(id, vacina, situacao="Agendado", dose=1):
    return {
        "id": id, "vacina": vacina, "vacina_titulo": f"Vacina {vacina}", "usuario_nome": "Maria",
        "data": "2026-12-10", "hora": "09:30:00", "dose": dose, "situacao": situacao,
    }


class FormatacaoTests(unittest.TestCase):
    def test_limpa_cpf_com_ou_sem_pontuacao(self):
        self.assertEqual(limpar_cpf("529.982.247-25"), "52998224725")
        self.assertEqual(limpar_cpf(" 52998224725 "), "52998224725")
        self.assertIsNone(limpar_cpf("5299822472"))
        self.assertEqual(formatar_cpf("52998224725"), "529.982.247-25")

    def test_le_data_e_hora_no_formato_brasileiro(self):
        self.assertEqual(ler_data("10/12/2026"), "2026-12-10")
        self.assertEqual(ler_data("29/02/2028"), "2028-02-29")
        for texto in ["2026-12-10", "31/02/2026", "10/12/26", "amanhã"]:
            self.assertIsNone(ler_data(texto))

        self.assertEqual(ler_hora("9:05"), "09:05")
        for texto in ["24:00", "09h30", ""]:
            self.assertIsNone(ler_hora(texto))

    def test_formata_agendas(self):
        self.assertEqual(
            formatar_agenda(agenda(1, 1)), "10/12/2026 às 09:30 — Vacina 1, dose 1: Agendado"
        )
        texto = formatar_agendas([agenda(1, 1), agenda(2, 1, dose=2)], "Seus agendamentos:")
        self.assertEqual(texto.splitlines()[0], "Seus agendamentos:")
        self.assertIn("dose 2", texto)
        self.assertEqual(formatar_agendas([], "Título"), "Nenhum agendamento encontrado.")

    def test_limita_listas_longas_ao_tamanho_aceito_pelo_telegram(self):
        # Uma vacina de 120 doses gerava uma mensagem maior que o limite de 4096 caracteres.
        agendas = [agenda(indice, 1, dose=indice) for indice in range(1, 121)]
        texto = formatar_agendas(agendas, "Agendamento realizado!")
        self.assertLess(len(texto), 4096)
        self.assertEqual(texto.count("•"), 20)
        self.assertTrue(texto.endswith("… e mais 100 agendamento(s)."))

    def test_vacina_so_fica_disponivel_se_o_estoque_cobre_todas_as_doses(self):
        vacina = {"titulo": "Tríplice", "doses": 3, "estoque_disponivel": 3}
        self.assertTrue(vacina_disponivel(vacina))
        self.assertEqual(texto_botao_vacina(vacina), "Tríplice (3 dose(s))")

        vacina["estoque_disponivel"] = 2
        self.assertFalse(vacina_disponivel(vacina))
        self.assertEqual(texto_botao_vacina(vacina), "Tríplice — indisponível")

    def test_agrupa_as_doses_agendadas_por_vacina(self):
        agendas = [
            agenda(1, 1, "Realizado"), agenda(2, 1), agenda(3, 1, dose=3),
            agenda(4, 2), agenda(5, 3, "Cancelado"),
        ]
        self.assertEqual(esquemas_agendados(agendas), [
            {"agenda": 2, "vacina": "Vacina 1", "doses": 2},
            {"agenda": 4, "vacina": "Vacina 2", "doses": 1},
        ])


class APITests(unittest.IsolatedAsyncioTestCase):
    def usar_respostas(self, tratar):
        # Substitui a rede por respostas simuladas, guardando as requisições feitas.
        self.requisicoes = []

        def registrar(requisicao):
            self.requisicoes.append(requisicao)
            return tratar(requisicao)

        transporte = httpx.MockTransport(registrar)
        patcher = patch(
            "api.httpx.AsyncClient",
            lambda **opcoes: CLIENTE_HTTP(transport=transporte, **opcoes),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    async def test_envia_a_chave_do_bot_e_o_chat(self):
        self.usar_respostas(lambda requisicao: httpx.Response(200, json=[]))
        with patch("config.BOT_API_KEY", "chave"), patch("config.API_URL", "http://api.test/api"):
            self.assertEqual(await api.agendas(123, cpf="52998224725", situacao="Agendado"), [])

        requisicao = self.requisicoes[0]
        self.assertEqual(requisicao.headers["X-Bot-Key"], "chave")
        self.assertEqual(requisicao.headers["X-Telegram-Chat-Id"], "123")
        self.assertEqual(str(requisicao.url), "http://api.test/api/bot/agendas/?cpf=52998224725&situacao=Agendado")

    async def test_envia_os_dados_em_json_e_aceita_resposta_vazia(self):
        self.usar_respostas(lambda requisicao: httpx.Response(204))
        self.assertIsNone(await api.sair(1))

        self.usar_respostas(lambda requisicao: httpx.Response(201, json=[agenda(1, 1)]))
        await api.agendar(1, {"vacina": 1, "data": "2026-12-10", "hora": "09:30"})
        self.assertEqual(json.loads(self.requisicoes[0].content)["hora"], "09:30")

    async def test_transforma_erros_da_api_em_mensagens(self):
        respostas = [
            (httpx.Response(400, json={"non_field_errors": ["CPF ou senha inválidos."]}), "CPF ou senha inválidos."),
            (httpx.Response(400, json=["A data e o horário não podem estar no passado."]), "A data e o horário não podem estar no passado."),
            (httpx.Response(403, json={"detail": "Entre antes."}), "Entre antes."),
            (httpx.Response(500, text="erro interno"), api.MENSAGEM_PADRAO),
        ]
        for resposta, mensagem in respostas:
            with self.subTest(status=resposta.status_code, mensagem=mensagem):
                self.usar_respostas(lambda requisicao: resposta)
                with self.assertRaises(api.ErroAPI) as contexto:
                    await api.conta(1)
                self.assertEqual(contexto.exception.mensagem, mensagem)
                self.assertEqual(contexto.exception.status, resposta.status_code)

    async def test_informa_quando_o_sistema_esta_fora_do_ar(self):
        def falhar(requisicao):
            raise httpx.ConnectError("sem conexão")

        self.usar_respostas(falhar)
        with self.assertRaises(api.ErroAPI) as contexto:
            await api.vacinas(1)
        self.assertIn("Não foi possível falar com o sistema", contexto.exception.mensagem)


class AplicacaoTests(unittest.TestCase):
    def test_todos_os_comandos_ficam_em_uma_unica_conversa(self):
        # Com uma conversa por comando, um fluxo deixado pela metade capturava
        # as mensagens do fluxo seguinte (por exemplo, a data tratada como CPF).
        aplicacao = bot.criar_aplicacao("123456:token-de-teste")
        conversas = [h for h in aplicacao.handlers[0] if isinstance(h, bot.ConversationHandler)]
        self.assertEqual(len(conversas), 1)
        self.assertTrue(conversas[0].allow_reentry)

        comandos = set()
        for entrada in conversas[0].entry_points:
            comandos.update(entrada.commands)

        esperados = {"start", "ajuda", "cadastrar", "entrar", "sair", "agendamentos", "agendar", "cancelar", "cancelar_operacao"}
        self.assertEqual(comandos, esperados)


if __name__ == "__main__":
    unittest.main()
