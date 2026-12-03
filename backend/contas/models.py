from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q

from usuarios.validators import validar_cpf


class ContaManager(BaseUserManager):
    def create_user(self, cpf, nome, password, perfil, usuario=None):
        conta = self.model(cpf=cpf, nome=nome, perfil=perfil, usuario=usuario)
        conta.set_password(password)
        conta.save(using=self._db)
        return conta

    # Usado pelo comando createsuperuser para criar o primeiro Administrador.
    def create_superuser(self, cpf, nome, password):
        return self.create_user(cpf, nome, password, Conta.Perfil.ADMINISTRADOR)


class Conta(AbstractBaseUser):
    class Perfil(models.TextChoices):
        PACIENTE = "Paciente", "Paciente"
        GESTOR = "Gestor", "Gestor"
        ADMINISTRADOR = "Administrador", "Administrador"

    cpf = models.CharField(max_length=11, unique=True, validators=[validar_cpf])
    nome = models.CharField(max_length=60)
    perfil = models.CharField(max_length=13, choices=Perfil.choices)
    usuario = models.OneToOneField(
        "usuarios.Usuario", on_delete=models.CASCADE, null=True, blank=True, related_name="conta"
    )
    telegram_chat_id = models.BigIntegerField(null=True, blank=True, unique=True)
    is_active = models.BooleanField(default=True)

    objects = ContaManager()

    USERNAME_FIELD = "cpf"
    REQUIRED_FIELDS = ["nome"]

    class Meta:
        db_table = "contas"
        ordering = ["nome", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(perfil="Paciente") | Q(usuario__isnull=False),
                name="conta_paciente_com_usuario",
            ),
        ]

    def __str__(self):
        return self.nome
