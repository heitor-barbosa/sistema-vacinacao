from rest_framework import generics, permissions
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.response import Response

from .models import Conta
from .serializers import GestorSerializer, LoginSerializer


class EhAdministrador(permissions.BasePermission):
    def has_permission(self, request, view):
        conta = request.user
        return conta is not None and conta.perfil == Conta.Perfil.ADMINISTRADOR


class LoginAPIView(generics.GenericAPIView):
    serializer_class = LoginSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        conta = serializer.validated_data["conta"]
        token, _ = Token.objects.get_or_create(user=conta)

        return Response({"token": token.key, "nome": conta.nome, "perfil": conta.perfil})


class GestorCreateAPIView(generics.CreateAPIView):
    serializer_class = GestorSerializer
    authentication_classes = [TokenAuthentication]
    permission_classes = [EhAdministrador]
