"""Chamadas à API do sistema. O bot não acessa o banco: todas as regras ficam no backend."""

import httpx

import config

MENSAGEM_PADRAO = "O sistema não conseguiu atender ao pedido. Tente novamente mais tarde."


class ErroAPI(Exception):
    def __init__(self, mensagem, status=None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.status = status


def juntar_mensagens(dados, mensagens):
    # Os erros do DRF podem vir como texto, lista ou dicionário por campo.
    if isinstance(dados, dict):
        for valor in dados.values():
            juntar_mensagens(valor, mensagens)
    elif isinstance(dados, list):
        for valor in dados:
            juntar_mensagens(valor, mensagens)
    else:
        mensagens.append(str(dados))


def ler_erro(resposta):
    try:
        dados = resposta.json()
    except ValueError:
        return MENSAGEM_PADRAO

    mensagens = []
    juntar_mensagens(dados, mensagens)
    return "\n".join(mensagens) or MENSAGEM_PADRAO


async def requisicao(metodo, caminho, chat_id, dados=None, parametros=None):
    cabecalhos = {"X-Bot-Key": config.BOT_API_KEY, "X-Telegram-Chat-Id": str(chat_id)}
    try:
        async with httpx.AsyncClient(base_url=config.API_URL, timeout=10) as cliente:
            resposta = await cliente.request(
                metodo, caminho, json=dados, params=parametros, headers=cabecalhos
            )
    except httpx.HTTPError:
        raise ErroAPI("Não foi possível falar com o sistema agora. Tente novamente mais tarde.")

    if resposta.status_code >= 400:
        raise ErroAPI(ler_erro(resposta), resposta.status_code)

    if not resposta.content:
        return None
    return resposta.json()


async def cadastrar(chat_id, cpf, data_nascimento, senha):
    dados = {"cpf": cpf, "data_nascimento": data_nascimento, "senha": senha}
    return await requisicao("POST", "/bot/cadastro/", chat_id, dados)


async def entrar(chat_id, cpf, senha):
    return await requisicao("POST", "/bot/entrar/", chat_id, {"cpf": cpf, "senha": senha})


async def sair(chat_id):
    return await requisicao("POST", "/bot/sair/", chat_id)


async def conta(chat_id):
    return await requisicao("GET", "/bot/conta/", chat_id)


async def vacinas(chat_id):
    return await requisicao("GET", "/bot/vacinas/", chat_id)


async def agendas(chat_id, cpf=None, situacao=None):
    parametros = {}
    if cpf:
        parametros["cpf"] = cpf
    if situacao:
        parametros["situacao"] = situacao
    return await requisicao("GET", "/bot/agendas/", chat_id, parametros=parametros)


async def agendar(chat_id, dados):
    return await requisicao("POST", "/bot/agendas/", chat_id, dados)


async def cancelar(chat_id, agenda_id):
    return await requisicao("POST", f"/bot/agendas/{agenda_id}/cancelar/", chat_id)
