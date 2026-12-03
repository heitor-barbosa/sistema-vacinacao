from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler

from .services import AgendaInvalida, VacinaIndisponivel


def tratar_erro(erro, contexto):
    if isinstance(erro, VacinaIndisponivel):
        erro = APIException(str(erro), code="vacina_indisponivel")
        erro.status_code = status.HTTP_409_CONFLICT
    elif isinstance(erro, AgendaInvalida):
        erro = ValidationError({erro.campo: str(erro)})

    return exception_handler(erro, contexto)
