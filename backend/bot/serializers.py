from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from contas.models import Conta
from usuarios.models import Usuario
from vacinacao.models import Vacina


class ContaBotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conta
        fields = ["cpf", "nome", "perfil"]


class CadastroSerializer(serializers.Serializer):
    cpf = serializers.CharField()
    data_nascimento = serializers.DateField()
    senha = serializers.CharField(write_only=True)

    def validate_senha(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        paciente = Usuario.objects.filter(
            cpf=attrs["cpf"], data_nascimento=attrs["data_nascimento"]
        ).first()
        if paciente is None:
            raise serializers.ValidationError(
                "Não encontramos um paciente com esse CPF e essa data de nascimento."
            )

        if Conta.objects.filter(cpf=paciente.cpf).exists():
            raise serializers.ValidationError("Já existe uma conta com esse CPF. Use a opção de entrar.")

        attrs["paciente"] = paciente
        return attrs

    def create(self, validated_data):
        paciente = validated_data["paciente"]
        return Conta.objects.create_user(
            cpf=paciente.cpf,
            nome=paciente.nome,
            password=validated_data["senha"],
            perfil=Conta.Perfil.PACIENTE,
            usuario=paciente,
        )


class EntrarSerializer(serializers.Serializer):
    cpf = serializers.CharField()
    senha = serializers.CharField(write_only=True)

    def validate(self, attrs):
        conta = authenticate(username=attrs["cpf"], password=attrs["senha"])
        if conta is None:
            raise serializers.ValidationError("CPF ou senha inválidos.")

        attrs["conta"] = conta
        return attrs


class AgendamentoBotSerializer(serializers.Serializer):
    cpf = serializers.CharField(required=False)
    vacina = serializers.PrimaryKeyRelatedField(queryset=Vacina.objects.all())
    data = serializers.DateField()
    hora = serializers.TimeField()
    observacoes = serializers.CharField(max_length=200, required=False, default="")

    def validate(self, attrs):
        agora = timezone.localtime()
        data_passada = attrs["data"] < agora.date()
        hora_passada = attrs["data"] == agora.date() and attrs["hora"] < agora.time()

        if data_passada or hora_passada:
            raise serializers.ValidationError(
                "A data e o horário do agendamento não podem estar no passado."
            )
        return attrs
