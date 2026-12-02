from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Conta


class LoginSerializer(serializers.Serializer):
    cpf = serializers.CharField()
    senha = serializers.CharField(write_only=True)

    def validate(self, attrs):
        conta = authenticate(username=attrs["cpf"], password=attrs["senha"])
        if conta is None:
            raise serializers.ValidationError("CPF ou senha inválidos.")

        # Os pacientes acessam o sistema somente pelo bot do Telegram.
        if conta.perfil == Conta.Perfil.PACIENTE:
            raise serializers.ValidationError("Acesso permitido somente a gestores e administradores.")

        attrs["conta"] = conta
        return attrs


class GestorSerializer(serializers.ModelSerializer):
    senha = serializers.CharField(write_only=True)

    class Meta:
        model = Conta
        fields = ["id", "cpf", "nome", "perfil", "senha"]
        read_only_fields = ["perfil"]

    def validate_senha(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        return Conta.objects.create_user(
            cpf=validated_data["cpf"],
            nome=validated_data["nome"],
            password=validated_data["senha"],
            perfil=Conta.Perfil.GESTOR,
        )
