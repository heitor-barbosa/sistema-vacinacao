"""Leitura do que o usuário digita e montagem dos textos enviados pelo bot."""

import re
from datetime import datetime

LIMITE_DE_AGENDAS = 20


def limpar_cpf(texto):
    # Aceita o CPF com ou sem pontuação; devolve None se não tiver 11 dígitos.
    cpf = re.sub(r"\D", "", texto)
    if len(cpf) != 11:
        return None
    return cpf


def ler_data(texto):
    # Converte dd/mm/aaaa para o formato da API (aaaa-mm-dd).
    try:
        data = datetime.strptime(texto.strip(), "%d/%m/%Y")
    except ValueError:
        return None
    return data.date().isoformat()


def ler_hora(texto):
    try:
        hora = datetime.strptime(texto.strip(), "%H:%M")
    except ValueError:
        return None
    return hora.strftime("%H:%M")


def formatar_data(data_iso):
    data = datetime.strptime(data_iso, "%Y-%m-%d")
    return data.strftime("%d/%m/%Y")


def formatar_cpf(cpf):
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"


def vacina_disponivel(vacina):
    # O agendamento reserva todas as doses do esquema; por isso, o estoque precisa cobrir todas (RN05).
    return vacina["estoque_disponivel"] >= vacina["doses"]


def texto_botao_vacina(vacina):
    if vacina_disponivel(vacina):
        return f"{vacina['titulo']} ({vacina['doses']} dose(s))"
    return f"{vacina['titulo']} — indisponível"


def formatar_agenda(agenda):
    data = formatar_data(agenda["data"])
    hora = agenda["hora"][:5]
    return f"{data} às {hora} — {agenda['vacina_titulo']}, dose {agenda['dose']}: {agenda['situacao']}"


def formatar_agendas(agendas, titulo):
    if not agendas:
        return "Nenhum agendamento encontrado."

    # O Telegram recusa mensagens com mais de 4096 caracteres; por isso, a lista é limitada.
    linhas = [titulo, ""]
    for agenda in agendas[:LIMITE_DE_AGENDAS]:
        linhas.append(f"• {formatar_agenda(agenda)}")

    restantes = len(agendas) - LIMITE_DE_AGENDAS
    if restantes > 0:
        linhas.append(f"… e mais {restantes} agendamento(s).")
    return "\n".join(linhas)


def esquemas_agendados(agendas):
    """Agrupa por vacina as doses Agendado. Cancelar uma delas cancela todo o esquema."""
    esquemas = {}
    for agenda in agendas:
        if agenda["situacao"] != "Agendado":
            continue

        if agenda["vacina"] not in esquemas:
            esquemas[agenda["vacina"]] = {
                "agenda": agenda["id"],
                "vacina": agenda["vacina_titulo"],
                "doses": 0,
            }
        esquemas[agenda["vacina"]]["doses"] += 1

    return list(esquemas.values())
