from django.db.models import Case, Count, IntegerField, OuterRef, Q, RestrictedError, Subquery, Sum, When
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from contas.permissions import EhPaciente

from .models import Agenda, Lote, Vacina
from .serializers import (
    AgendaFiltroSerializer,
    AgendaSerializer,
    BaixaSerializer,
    LoteFiltroSerializer,
    LoteSerializer,
    MinhaAgendaSerializer,
    VacinaSerializer,
)
from .services import cancelar_agendas_sem_comparecimento, criar_agendas, dar_baixa


def get_agendas_queryset(parametros):
    serializer = AgendaFiltroSerializer(data=parametros)
    serializer.is_valid(raise_exception=True)
    filtros = serializer.validated_data

    cancelar_agendas_sem_comparecimento()
    agendas = Agenda.objects.select_related("usuario", "vacina", "lote")

    if "data" in filtros:
        agendas = agendas.filter(data=filtros["data"])

    if "situacao" in filtros:
        agendas = agendas.filter(situacao=filtros["situacao"])

    if "usuario" in filtros:
        agendas = agendas.filter(usuario=filtros["usuario"])

    # A prioridade garante a ordem exigida: Agendado, Realizado e Cancelado.
    ordem_situacao = Case(
        When(situacao=Agenda.Situacao.AGENDADO, then=0),
        When(situacao=Agenda.Situacao.REALIZADO, then=1),
        default=2,
        output_field=IntegerField(),
    )
    agendas = agendas.order_by(ordem_situacao, "data", "hora", "id")

    return agendas


def get_vacinas_queryset():
    # O estoque exibido com a vacina já desconsidera as reservas de quem não compareceu (RN21).
    cancelar_agendas_sem_comparecimento()
    # Somar lotes separadamente evita multiplicar suas quantidades pelo número de agendas.
    lotes = Lote.objects.filter(vacina=OuterRef("pk"), validade__gte=timezone.localdate())
    totais = lotes.order_by().values("vacina").annotate(total=Sum("quantidade"))
    return Vacina.objects.annotate(
        estoque_lotes=Coalesce(Subquery(totais.values("total")), 0),
        doses_reservadas=Count("agendas", filter=Q(agendas__situacao=Agenda.Situacao.AGENDADO)),
    ).order_by("titulo", "id")


class VacinaListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = VacinaSerializer

    def get_queryset(self):
        return get_vacinas_queryset()


class VacinaDetailAPIView(generics.RetrieveDestroyAPIView):
    serializer_class = VacinaSerializer

    def get_queryset(self):
        return get_vacinas_queryset()


class LoteListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = LoteSerializer

    def get_queryset(self):
        serializer = LoteFiltroSerializer(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        filtros = serializer.validated_data

        lotes = Lote.objects.select_related("vacina")

        if "vacina" in filtros:
            lotes = lotes.filter(vacina=filtros["vacina"])

        return lotes


class LoteDetailAPIView(generics.RetrieveDestroyAPIView):
    queryset = Lote.objects.select_related("vacina")
    serializer_class = LoteSerializer

    def perform_destroy(self, instance):
        # Um lote já usado em uma aplicação não pode ser excluído (RN08).
        try:
            instance.delete()
        except RestrictedError:
            raise ValidationError({"detail": "O lote já foi utilizado em uma aplicação e não pode ser excluído."})


class AgendaListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = AgendaSerializer

    def get_queryset(self):
        return get_agendas_queryset(self.request.query_params)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        agendas = criar_agendas(**serializer.validated_data)
        resposta = self.get_serializer(agendas, many=True)

        return Response(
            resposta.data,
            status=status.HTTP_201_CREATED,
        )


class AgendaDetailAPIView(generics.RetrieveDestroyAPIView):
    serializer_class = AgendaSerializer

    def get_queryset(self):
        cancelar_agendas_sem_comparecimento()
        return Agenda.objects.select_related("usuario", "vacina", "lote")


class AgendaHojeAPIView(generics.ListAPIView):
    serializer_class = AgendaSerializer

    def get_queryset(self):
        agendas = get_agendas_queryset(self.request.query_params)
        hoje = timezone.localdate()
        agendas = agendas.filter(data=hoje)

        return agendas


class MinhasAgendasAPIView(generics.ListAPIView):
    permission_classes = [EhPaciente]
    serializer_class = MinhaAgendaSerializer

    def get_queryset(self):
        # O paciente vem da conta logada; nenhum parâmetro da requisição é usado.
        return get_agendas_queryset({"usuario": self.request.user.usuario_id})


class AgendaBaixaAPIView(generics.GenericAPIView):
    queryset = Agenda.objects.select_related("usuario", "vacina")
    serializer_class = BaixaSerializer

    def post(self, request, *args, **kwargs):
        agenda = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        situacao = serializer.validated_data["situacao"]
        agenda = dar_baixa(agenda, situacao)
        resposta = AgendaSerializer(agenda, context=self.get_serializer_context())

        return Response(resposta.data)
