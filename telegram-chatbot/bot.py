"""Chatbot do Telegram do SIGV: consulta, agenda e cancela agendamentos pela API do sistema."""

import logging
from urllib.parse import urlparse
from warnings import filterwarnings

from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)
from telegram.warnings import PTBUserWarning

import api
import config
from formatacao import (
    esquemas_agendados,
    formatar_agendas,
    formatar_cpf,
    formatar_data,
    ler_data,
    ler_hora,
    limpar_cpf,
    texto_botao_vacina,
    vacina_disponivel,
)

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
# Evita registrar nos logs as URLs do Telegram, que contêm o token do bot.
logging.getLogger("httpx").setLevel(logging.WARNING)
# Aviso informativo da biblioteca sobre botões dentro de conversas; o comportamento é o esperado.
filterwarnings("ignore", message=r".*CallbackQueryHandler", category=PTBUserWarning)

logger = logging.getLogger(__name__)

TEXTO = filters.TEXT & ~filters.COMMAND
FIM = ConversationHandler.END

# Etapas das conversas.
(
    CADASTRO_CPF, CADASTRO_NASCIMENTO, CADASTRO_SENHA,
    ENTRAR_CPF, ENTRAR_SENHA,
    PACIENTE_CPF,
    AGENDAR_VACINA, AGENDAR_DATA, AGENDAR_HORA, AGENDAR_CONFIRMACAO,
    CANCELAR_ESQUEMA, CANCELAR_CONFIRMACAO,
) = range(12)

AJUDA = """Olá! Sou o assistente de vacinação do SIGV.

/cadastrar — criar sua conta (você precisa estar cadastrado como paciente)
/entrar — entrar com CPF e senha
/agendamentos — ver seus agendamentos
/agendar — agendar uma vacina
/cancelar — cancelar um agendamento
/sair — desconectar este chat
/cancelar_operacao — interromper o que estiver fazendo"""

COMANDOS = [
    BotCommand("agendamentos", "Ver agendamentos"),
    BotCommand("agendar", "Agendar uma vacina"),
    BotCommand("cancelar", "Cancelar um agendamento"),
    BotCommand("entrar", "Entrar com CPF e senha"),
    BotCommand("cadastrar", "Criar sua conta"),
    BotCommand("sair", "Desconectar este chat"),
    BotCommand("cancelar_operacao", "Interromper a operação atual"),
    BotCommand("ajuda", "Ver os comandos"),
]


def teclado_confirmacao():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("Confirmar", callback_data="confirmar"),
        InlineKeyboardButton("Desistir", callback_data="desistir"),
    ]])


async def responder(update, texto, teclado=None):
    await update.effective_message.reply_text(texto, reply_markup=teclado)


async def tratar_erro(update, erro):
    mensagem = erro.mensagem
    if erro.status == 403:
        mensagem += "\nUse /entrar ou /cadastrar."
    elif erro.status == 404:
        mensagem = "Não encontrei esse registro. Confira os dados e use o comando novamente."

    await responder(update, mensagem)
    return FIM


async def apagar_mensagem_da_senha(update):
    # A senha não deve ficar no histórico do chat.
    try:
        await update.message.delete()
    except TelegramError:
        logger.warning("Não foi possível apagar a mensagem com a senha.")


# ---------- Comandos simples ----------

async def ajuda(update, context):
    context.user_data.clear()
    await responder(update, AJUDA)
    return FIM


async def sair(update, context):
    try:
        await api.sair(update.effective_chat.id)
    except api.ErroAPI as erro:
        return await tratar_erro(update, erro)

    context.user_data.clear()
    await responder(update, "Você saiu. Use /entrar para acessar novamente.")
    return FIM


async def opcao_expirada(update, context):
    await update.callback_query.answer("Esta opção expirou. Use o comando novamente.")


async def mensagem_avulsa(update, context):
    # Texto fora do esperado, como uma mensagem enquanto o bot aguarda um botão.
    # Mostra a ajuda sem apagar os dados da conversa em andamento.
    await responder(update, AJUDA)


async def cancelar_operacao(update, context):
    context.user_data.clear()
    await responder(update, "Operação interrompida.")
    return FIM


# ---------- Cadastro e entrada ----------

async def iniciar_cadastro(update, context):
    context.user_data.clear()
    await responder(update, "Vamos criar sua conta. Informe o seu CPF.")
    return CADASTRO_CPF


async def receber_cpf_cadastro(update, context):
    cpf = limpar_cpf(update.message.text)
    if cpf is None:
        await responder(update, "CPF inválido. Informe os 11 dígitos.")
        return CADASTRO_CPF

    context.user_data["cpf"] = cpf
    await responder(update, "Informe a sua data de nascimento (dd/mm/aaaa).")
    return CADASTRO_NASCIMENTO


async def receber_nascimento(update, context):
    data = ler_data(update.message.text)
    if data is None:
        await responder(update, "Data inválida. Use o formato dd/mm/aaaa.")
        return CADASTRO_NASCIMENTO

    context.user_data["data_nascimento"] = data
    await responder(update, "Crie uma senha com pelo menos 8 caracteres. Vou apagar a mensagem dela do chat.")
    return CADASTRO_SENHA


async def receber_senha_cadastro(update, context):
    senha = update.message.text
    await apagar_mensagem_da_senha(update)
    dados = dict(context.user_data)
    context.user_data.clear()

    try:
        conta = await api.cadastrar(update.effective_chat.id, dados["cpf"], dados["data_nascimento"], senha)
    except api.ErroAPI as erro:
        await responder(update, f"{erro.mensagem}\nUse /cadastrar para tentar novamente.")
        return FIM

    await responder(update, f"Conta criada! Olá, {conta['nome']}.\n\n{AJUDA}")
    return FIM


async def iniciar_entrada(update, context):
    context.user_data.clear()
    await responder(update, "Informe o seu CPF.")
    return ENTRAR_CPF


async def receber_cpf_entrada(update, context):
    cpf = limpar_cpf(update.message.text)
    if cpf is None:
        await responder(update, "CPF inválido. Informe os 11 dígitos.")
        return ENTRAR_CPF

    context.user_data["cpf"] = cpf
    await responder(update, "Informe a sua senha. Vou apagar a mensagem dela do chat.")
    return ENTRAR_SENHA


async def receber_senha_entrada(update, context):
    senha = update.message.text
    await apagar_mensagem_da_senha(update)
    cpf = context.user_data.pop("cpf")

    try:
        conta = await api.entrar(update.effective_chat.id, cpf, senha)
    except api.ErroAPI as erro:
        await responder(update, f"{erro.mensagem}\nUse /entrar para tentar novamente.")
        return FIM

    await responder(update, f"Olá, {conta['nome']}! Você entrou como {conta['perfil']}.")
    return FIM


# ---------- Escolha do paciente ----------
# O paciente usa o próprio cadastro; o gestor informa o CPF do paciente atendido.

async def iniciar_fluxo(update, context, fluxo):
    context.user_data.clear()
    context.user_data["fluxo"] = fluxo

    try:
        conta = await api.conta(update.effective_chat.id)
    except api.ErroAPI as erro:
        return await tratar_erro(update, erro)

    if conta["perfil"] == "Paciente":
        return await continuar_fluxo(update, context)

    await responder(update, "Informe o CPF do paciente.")
    return PACIENTE_CPF


async def receber_cpf_paciente(update, context):
    cpf = limpar_cpf(update.message.text)
    if cpf is None:
        await responder(update, "CPF inválido. Informe os 11 dígitos.")
        return PACIENTE_CPF

    # Confere logo se o paciente existe, para não descobrir só no fim do fluxo.
    try:
        await api.agendas(update.effective_chat.id, cpf)
    except api.ErroAPI as erro:
        if erro.status != 404:
            return await tratar_erro(update, erro)
        await responder(update, "Não encontrei paciente com esse CPF. Informe outro CPF ou use /cancelar_operacao.")
        return PACIENTE_CPF

    context.user_data["cpf"] = cpf
    return await continuar_fluxo(update, context)


async def continuar_fluxo(update, context):
    fluxo = context.user_data["fluxo"]
    if fluxo == "agendamentos":
        return await mostrar_agendamentos(update, context)
    if fluxo == "agendar":
        return await mostrar_vacinas(update, context)
    return await mostrar_esquemas(update, context)


# ---------- Consulta ----------

async def iniciar_agendamentos(update, context):
    return await iniciar_fluxo(update, context, "agendamentos")


async def mostrar_agendamentos(update, context):
    cpf = context.user_data.get("cpf")
    try:
        agendas = await api.agendas(update.effective_chat.id, cpf)
    except api.ErroAPI as erro:
        return await tratar_erro(update, erro)

    titulo = "Seus agendamentos:"
    if cpf:
        titulo = f"Agendamentos do paciente {formatar_cpf(cpf)}:"
    await responder(update, formatar_agendas(agendas, titulo))
    return FIM


# ---------- Agendamento ----------

async def iniciar_agendamento(update, context):
    return await iniciar_fluxo(update, context, "agendar")


async def mostrar_vacinas(update, context):
    try:
        vacinas = await api.vacinas(update.effective_chat.id)
    except api.ErroAPI as erro:
        return await tratar_erro(update, erro)

    if not vacinas:
        await responder(update, "Não há vacinas cadastradas.")
        return FIM

    if not any(vacina_disponivel(vacina) for vacina in vacinas):
        await responder(update, "No momento, nenhuma vacina tem estoque disponível para agendamento.")
        return FIM

    context.user_data["vacinas"] = {vacina["id"]: vacina["titulo"] for vacina in vacinas}
    botoes = []
    for vacina in vacinas:
        # O Telegram não desabilita botões: a vacina indisponível só mostra um aviso ao ser tocada.
        acao = "vacina" if vacina_disponivel(vacina) else "indisponivel"
        botao = InlineKeyboardButton(texto_botao_vacina(vacina), callback_data=f"{acao}:{vacina['id']}")
        botoes.append([botao])

    await responder(update, "Escolha a vacina:", InlineKeyboardMarkup(botoes))
    return AGENDAR_VACINA


async def avisar_vacina_indisponivel(update, context):
    aviso = "Esta vacina não tem estoque disponível para todas as doses. Escolha outra vacina."
    await update.callback_query.answer(aviso, show_alert=True)
    return AGENDAR_VACINA


async def receber_vacina(update, context):
    consulta = update.callback_query
    await consulta.answer()
    vacina_id = int(consulta.data.split(":")[1])
    context.user_data["vacina"] = vacina_id

    titulo = context.user_data["vacinas"][vacina_id]
    await consulta.edit_message_text(f"Vacina: {titulo}")
    await responder(update, "Informe a data da primeira dose (dd/mm/aaaa).")
    return AGENDAR_DATA


async def receber_data(update, context):
    data = ler_data(update.message.text)
    if data is None:
        await responder(update, "Data inválida. Use o formato dd/mm/aaaa.")
        return AGENDAR_DATA

    context.user_data["data"] = data
    await responder(update, "Informe o horário (hh:mm).")
    return AGENDAR_HORA


async def receber_hora(update, context):
    hora = ler_hora(update.message.text)
    if hora is None:
        await responder(update, "Horário inválido. Use o formato hh:mm, por exemplo 09:30.")
        return AGENDAR_HORA

    context.user_data["hora"] = hora
    dados = dict(context.user_data)
    titulo = dados["vacinas"][dados["vacina"]]
    resumo = f"Confirma o agendamento?\n\nVacina: {titulo}\nPrimeira dose: {formatar_data(dados['data'])} às {hora}"
    if dados.get("cpf"):
        resumo += f"\nPaciente: {formatar_cpf(dados['cpf'])}"

    await responder(update, resumo, teclado_confirmacao())
    return AGENDAR_CONFIRMACAO


async def confirmar_agendamento(update, context):
    consulta = update.callback_query
    await consulta.answer()
    dados = dict(context.user_data)
    context.user_data.clear()

    if consulta.data == "desistir":
        await consulta.edit_message_text("Agendamento não realizado.")
        return FIM

    if "vacina" not in dados:
        await consulta.edit_message_text("Esta opção expirou. Use /agendar novamente.")
        return FIM

    agendamento = {"vacina": dados["vacina"], "data": dados["data"], "hora": dados["hora"]}
    if dados.get("cpf"):
        agendamento["cpf"] = dados["cpf"]

    try:
        agendas = await api.agendar(update.effective_chat.id, agendamento)
    except api.ErroAPI as erro:
        await consulta.edit_message_text(f"{erro.mensagem}\nUse /agendar para tentar novamente.")
        return FIM

    titulo = f"Agendamento realizado! {len(agendas)} dose(s) agendada(s):"
    await consulta.edit_message_text(formatar_agendas(agendas, titulo))
    return FIM


# ---------- Cancelamento ----------

async def iniciar_cancelamento(update, context):
    return await iniciar_fluxo(update, context, "cancelar")


async def mostrar_esquemas(update, context):
    cpf = context.user_data.get("cpf")
    try:
        agendas = await api.agendas(update.effective_chat.id, cpf, situacao="Agendado")
    except api.ErroAPI as erro:
        return await tratar_erro(update, erro)

    esquemas = esquemas_agendados(agendas)
    if not esquemas:
        await responder(update, "Não há agendamentos com situação Agendado.")
        return FIM

    context.user_data["esquemas"] = {esquema["agenda"]: esquema for esquema in esquemas}
    botoes = []
    for esquema in esquemas:
        texto = f"{esquema['vacina']} ({esquema['doses']} dose(s) agendada(s))"
        botoes.append([InlineKeyboardButton(texto, callback_data=f"esquema:{esquema['agenda']}")])

    await responder(update, "Qual agendamento deseja cancelar? Todas as doses agendadas da vacina serão canceladas.", InlineKeyboardMarkup(botoes))
    return CANCELAR_ESQUEMA


async def receber_esquema(update, context):
    consulta = update.callback_query
    await consulta.answer()
    agenda_id = int(consulta.data.split(":")[1])
    context.user_data["agenda"] = agenda_id

    esquema = context.user_data["esquemas"][agenda_id]
    pergunta = f"Cancelar as {esquema['doses']} dose(s) agendada(s) de {esquema['vacina']}?"
    await consulta.edit_message_text(pergunta, reply_markup=teclado_confirmacao())
    return CANCELAR_CONFIRMACAO


async def confirmar_cancelamento(update, context):
    consulta = update.callback_query
    await consulta.answer()
    agenda_id = context.user_data.get("agenda")
    context.user_data.clear()

    if consulta.data == "desistir":
        await consulta.edit_message_text("Nenhum agendamento foi cancelado.")
        return FIM

    if agenda_id is None:
        await consulta.edit_message_text("Esta opção expirou. Use /cancelar novamente.")
        return FIM

    try:
        agendas = await api.cancelar(update.effective_chat.id, agenda_id)
    except api.ErroAPI as erro:
        await consulta.edit_message_text(f"{erro.mensagem}\nUse /cancelar para tentar novamente.")
        return FIM

    titulo = f"Cancelamento realizado! {len(agendas)} dose(s) cancelada(s):"
    await consulta.edit_message_text(formatar_agendas(agendas, titulo))
    return FIM


# ---------- Montagem da aplicação ----------

async def registrar_comandos(aplicacao):
    # Mostra os comandos no menu do Telegram.
    await aplicacao.bot.set_my_commands(COMANDOS)


async def registrar_erro(update, context):
    logger.error("Erro ao tratar uma mensagem.", exc_info=context.error)


def criar_aplicacao(token):
    aplicacao = Application.builder().token(token).post_init(registrar_comandos).build()
    confirmacao = r"^(confirmar|desistir)$"

    # Uma única conversa para todo o bot: qualquer comando encerra o fluxo em andamento
    # e começa outro. Assim, uma conversa deixada pela metade não captura as mensagens seguintes.
    conversa = ConversationHandler(
        entry_points=[
            CommandHandler("cadastrar", iniciar_cadastro),
            CommandHandler("entrar", iniciar_entrada),
            CommandHandler("agendamentos", iniciar_agendamentos),
            CommandHandler("agendar", iniciar_agendamento),
            CommandHandler("cancelar", iniciar_cancelamento),
            CommandHandler(["start", "ajuda"], ajuda),
            CommandHandler("sair", sair),
            CommandHandler("cancelar_operacao", cancelar_operacao),
        ],
        states={
            CADASTRO_CPF: [MessageHandler(TEXTO, receber_cpf_cadastro)],
            CADASTRO_NASCIMENTO: [MessageHandler(TEXTO, receber_nascimento)],
            CADASTRO_SENHA: [MessageHandler(TEXTO, receber_senha_cadastro)],
            ENTRAR_CPF: [MessageHandler(TEXTO, receber_cpf_entrada)],
            ENTRAR_SENHA: [MessageHandler(TEXTO, receber_senha_entrada)],
            PACIENTE_CPF: [MessageHandler(TEXTO, receber_cpf_paciente)],
            AGENDAR_VACINA: [
                CallbackQueryHandler(receber_vacina, pattern=r"^vacina:\d+$"),
                CallbackQueryHandler(avisar_vacina_indisponivel, pattern=r"^indisponivel:\d+$"),
            ],
            AGENDAR_DATA: [MessageHandler(TEXTO, receber_data)],
            AGENDAR_HORA: [MessageHandler(TEXTO, receber_hora)],
            AGENDAR_CONFIRMACAO: [CallbackQueryHandler(confirmar_agendamento, pattern=confirmacao)],
            CANCELAR_ESQUEMA: [CallbackQueryHandler(receber_esquema, pattern=r"^esquema:\d+$")],
            CANCELAR_CONFIRMACAO: [CallbackQueryHandler(confirmar_cancelamento, pattern=confirmacao)],
        },
        fallbacks=[],
        allow_reentry=True,
    )
    aplicacao.add_handler(conversa)

    # Fora de uma conversa: botões antigos e textos soltos.
    aplicacao.add_handler(CallbackQueryHandler(opcao_expirada))
    aplicacao.add_handler(MessageHandler(TEXTO, mensagem_avulsa))
    aplicacao.add_error_handler(registrar_erro)
    return aplicacao


def main():
    if not config.TELEGRAM_BOT_TOKEN or not config.BOT_API_KEY:
        raise SystemExit("Defina TELEGRAM_BOT_TOKEN e BOT_API_KEY no .env.")

    aplicacao = criar_aplicacao(config.TELEGRAM_BOT_TOKEN)

    if config.TELEGRAM_MODO == "polling":
        logger.info("Bot em modo polling.")
        aplicacao.run_polling(allowed_updates=Update.ALL_TYPES)
        return

    if config.TELEGRAM_MODO != "webhook":
        raise SystemExit("TELEGRAM_MODO deve ser polling ou webhook.")
    if not config.TELEGRAM_WEBHOOK_URL or not config.TELEGRAM_WEBHOOK_SECRET:
        raise SystemExit("No modo webhook, defina TELEGRAM_WEBHOOK_URL e TELEGRAM_WEBHOOK_SECRET.")

    # O Telegram envia as mensagens para a URL pública, que precisa usar HTTPS.
    caminho = urlparse(config.TELEGRAM_WEBHOOK_URL).path.lstrip("/")
    logger.info("Bot em modo webhook, ouvindo a porta %s.", config.TELEGRAM_WEBHOOK_PORTA)
    aplicacao.run_webhook(
        listen="0.0.0.0",
        port=config.TELEGRAM_WEBHOOK_PORTA,
        url_path=caminho,
        webhook_url=config.TELEGRAM_WEBHOOK_URL,
        secret_token=config.TELEGRAM_WEBHOOK_SECRET,
        allowed_updates=Update.ALL_TYPES,
    )


if __name__ == "__main__":
    main()
