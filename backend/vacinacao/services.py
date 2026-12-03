from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.db import transaction
from django.db.models import F, Q, Sum
from django.utils import timezone

from .models import Agenda, Lote, Vacina

# Tempo após o horário da agenda para considerar que o paciente não compareceu (RN21).
TOLERANCIA_COMPARECIMENTO = timedelta(minutes=30)


class VacinaIndisponivel(Exception):
    pass


class AgendaInvalida(Exception):
    def __init__(self, mensagem, campo="detail"):
        super().__init__(mensagem)
        self.campo = campo


def cancelar_agendas_sem_comparecimento():
    # Agenda Agendado com 30 minutos de atraso vira Cancelado e libera a reserva (RN21, RN07).
    # A data da situação é a do agendamento, pois a verificação acontece na próxima consulta.
    limite = timezone.localtime() - TOLERANCIA_COMPARECIMENTO
    dias_anteriores = Q(data__lt=limite.date())
    mesmo_dia_vencido = Q(data=limite.date(), hora__lte=limite.time())

    agendas_vencidas = Agenda.objects.filter(situacao=Agenda.Situacao.AGENDADO)
    agendas_vencidas = agendas_vencidas.filter(dias_anteriores | mesmo_dia_vencido)
    agendas_vencidas.update(situacao=Agenda.Situacao.CANCELADO, data_situacao=F("data"))


def calcular_estoque(vacina, data):
    # Estoque em lotes: doses dos lotes válidos na data, inclusive no dia da validade (RN03).
    lotes_validos = Lote.objects.filter(vacina=vacina, validade__gte=data)
    estoque_lotes = lotes_validos.aggregate(total=Sum("quantidade"))["total"] or 0

    # Cada agenda Agendado reserva uma dose (RN04); cancelar ou excluir libera a reserva (RN07).
    doses_reservadas = Agenda.objects.filter(vacina=vacina, situacao=Agenda.Situacao.AGENDADO).count()

    # Se lotes vencerem e as reservas passarem do estoque em lotes, o disponível fica em zero (RN04).
    estoque_disponivel = max(estoque_lotes - doses_reservadas, 0)

    return {
        "estoque_lotes": estoque_lotes,
        "doses_reservadas": doses_reservadas,
        "estoque_disponivel": estoque_disponivel,
    }


def calcular_datas_das_doses(vacina, data):
    unidades = {
        Vacina.Periodicidade.DIAS: "days",
        Vacina.Periodicidade.SEMANAS: "weeks",
        Vacina.Periodicidade.MESES: "months",
        Vacina.Periodicidade.ANOS: "years",
    }
    datas = [data]
    for indice in range(1, vacina.doses):
        try:
            datas.append(data + relativedelta(**{
                unidades[vacina.periodicidade]: indice * vacina.intervalo
            }))
        except (ValueError, OverflowError) as erro:
            raise AgendaInvalida("As doses ultrapassam o limite de datas permitido.", campo="data") from erro
    return datas


def bloquear_lotes(vacina):
    # Bloqueia os lotes da vacina até o fim da transação. Assim, agendamentos simultâneos
    # da mesma vacina são feitos um de cada vez e não reservam as mesmas doses.
    list(Lote.objects.select_for_update().filter(vacina=vacina))


@transaction.atomic
def criar_agendas(*, usuario, vacina, data, hora, observacoes=""):
    datas = calcular_datas_das_doses(vacina, data)

    bloquear_lotes(vacina)
    cancelar_agendas_sem_comparecimento()

    # O estoque disponível na data da primeira dose precisa cobrir todas as doses (RN05, D14 e D24).
    estoque = calcular_estoque(vacina, data)
    if estoque["estoque_disponivel"] < len(datas):
        raise VacinaIndisponivel(
            f"Vacina indisponível: não há doses suficientes da vacina {vacina.titulo} em estoque. "
            "O agendamento não foi realizado."
        )

    agendas = []
    for dose, data_dose in enumerate(datas, start=1):
        agendas.append(Agenda(
            usuario=usuario, vacina=vacina, data=data_dose, hora=hora,
            dose=dose, observacoes=observacoes,
        ))
    return Agenda.objects.bulk_create(agendas)


def consumir_lote(vacina, data):
    # Escolhe o lote válido na data, com doses, que vence primeiro (RN06, D18).
    # O bloqueio impede que duas baixas simultâneas descontem a mesma dose.
    lotes_com_doses = Lote.objects.select_for_update().filter(
        vacina=vacina, validade__gte=data, quantidade__gt=0,
    )
    lote = lotes_com_doses.order_by("validade", "id").first()
    if lote is None:
        # Sem lote válido, a baixa é recusada e a agenda continua Agendado (D19).
        raise AgendaInvalida(
            f"Não há lote válido da vacina {vacina.titulo} em estoque. "
            "A aplicação não foi registrada."
        )

    lote.quantidade -= 1
    lote.save(update_fields=["quantidade"])
    return lote


@transaction.atomic
def dar_baixa(agenda, situacao):
    # Após a tolerância, a agenda já foi cancelada por não comparecimento e não recebe baixa (RN21).
    cancelar_agendas_sem_comparecimento()

    # Bloqueia a agenda e relê sua situação: duas baixas da mesma agenda não descontam o estoque duas vezes.
    agenda = Agenda.objects.select_for_update().get(pk=agenda.pk)
    if agenda.situacao != Agenda.Situacao.AGENDADO:
        raise AgendaInvalida("Somente agendas com situação Agendado podem receber baixa.")

    hoje = timezone.localdate()
    if situacao == Agenda.Situacao.REALIZADO:
        agenda.lote = consumir_lote(agenda.vacina, hoje)

    agenda.situacao = situacao
    agenda.data_situacao = hoje
    agenda.save(update_fields=["situacao", "data_situacao", "lote"])
    return agenda


@transaction.atomic
def cancelar_esquema(agenda):
    # O esquema é formado pelas doses Agendado do mesmo paciente e da mesma vacina.
    agendas = Agenda.objects.select_for_update().filter(
        usuario=agenda.usuario_id,
        vacina=agenda.vacina_id,
        situacao=Agenda.Situacao.AGENDADO,
    )
    canceladas = []
    for agenda_do_esquema in agendas:
        canceladas.append(dar_baixa(agenda_do_esquema, Agenda.Situacao.CANCELADO))
    return canceladas
