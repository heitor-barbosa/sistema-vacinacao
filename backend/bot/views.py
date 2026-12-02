from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from contas.models import Conta
from usuarios.models import Usuario
from vacinacao.models import Agenda, Vacina
from vacinacao.serializers import AgendaSerializer, VacinaSerializer
from vacinacao.services import cancelar_esquema, criar_agendas
from vacinacao.views import get_agendas_queryset, get_vacinas_queryset

from .authentication import BotAuthentication, ContaVinculada
from .serializers import (
    AgendamentoBotSerializer,
    CadastroSerializer,
    ContaBotSerializer,
    EntrarSerializer,
)
from .services import vincular_chat


def get_paciente(conta, cpf):
    # O paciente só acessa o próprio cadastro; o gestor escolhe qualquer paciente pelo CPF.
    if conta.perfil == Conta.Perfil.PACIENTE:
        return conta.usuario

    if not cpf:
        raise ValidationError({"cpf": "Informe o CPF do paciente."})
    return get_object_or_404(Usuario, cpf=cpf)


class BotAPIView(generics.GenericAPIView):
    authentication_classes = [BotAuthentication]
    permission_classes = [ContaVinculada]


class CadastroAPIView(BotAPIView):
    permission_classes = [AllowAny]
    serializer_class = CadastroSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        conta = serializer.save()
        vincular_chat(conta, request.auth)

        return Response(ContaBotSerializer(conta).data, status=status.HTTP_201_CREATED)


class EntrarAPIView(BotAPIView):
    permission_classes = [AllowAny]
    serializer_class = EntrarSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        conta = serializer.validated_data["conta"]
        vincular_chat(conta, request.auth)

        return Response(ContaBotSerializer(conta).data)


class SairAPIView(BotAPIView):
    def post(self, request, *args, **kwargs):
        conta = request.user
        conta.telegram_chat_id = None
        conta.save(update_fields=["telegram_chat_id"])

        return Response(status=status.HTTP_204_NO_CONTENT)


class ContaAPIView(BotAPIView):
    def get(self, request, *args, **kwargs):
        return Response(ContaBotSerializer(request.user).data)


class VacinaListAPIView(BotAPIView, generics.ListAPIView):
    serializer_class = VacinaSerializer

    def get_queryset(self):
        # Chama cancelar_agendas_sem_comparecimento antes de calcular o estoque exibido no bot (RN21).
        return get_vacinas_queryset()


class AgendaListCreateAPIView(BotAPIView, generics.ListAPIView):
    serializer_class = AgendaSerializer

    def get_queryset(self):
        paciente = get_paciente(self.request.user, self.request.query_params.get("cpf"))
        filtros = {"usuario": paciente.pk}

        situacao = self.request.query_params.get("situacao")
        if situacao:
            filtros["situacao"] = situacao

        return get_agendas_queryset(filtros)

    def post(self, request, *args, **kwargs):
        serializer = AgendamentoBotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dados = serializer.validated_data

        paciente = get_paciente(request.user, dados.get("cpf"))
        agendas = criar_agendas(
            usuario=paciente,
            vacina=dados["vacina"],
            data=dados["data"],
            hora=dados["hora"],
            observacoes=dados["observacoes"],
        )
        resposta = AgendaSerializer(agendas, many=True)

        return Response(resposta.data, status=status.HTTP_201_CREATED)


class AgendaCancelarAPIView(BotAPIView):
    def get_queryset(self):
        agendas = Agenda.objects.select_related("usuario", "vacina")
        conta = self.request.user

        # O paciente não enxerga as agendas de outros pacientes.
        if conta.perfil == Conta.Perfil.PACIENTE:
            agendas = agendas.filter(usuario=conta.usuario)

        return agendas

    def post(self, request, *args, **kwargs):
        agenda = self.get_object()
        if agenda.situacao != Agenda.Situacao.AGENDADO:
            raise ValidationError("Somente agendas com situação Agendado podem ser canceladas.")

        canceladas = cancelar_esquema(agenda)
        resposta = AgendaSerializer(canceladas, many=True)

        return Response(resposta.data)
