from rest_framework import permissions

from .models import Conta


class EhOperador(permissions.IsAuthenticated):
    """Permissão padrão da API: gestores e administradores."""

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.perfil != Conta.Perfil.PACIENTE


class EhPaciente(permissions.IsAuthenticated):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.perfil == Conta.Perfil.PACIENTE
