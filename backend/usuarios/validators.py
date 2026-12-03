from django.core.exceptions import ValidationError


def validar_cpf(cpf):
    mensagem = "Informe um CPF válido, com 11 dígitos e sem pontuação."
    if len(cpf) != 11 or not cpf.isdigit() or cpf == cpf[0] * 11:
        raise ValidationError(mensagem)

    # Os dois últimos dígitos são verificadores, calculados a partir dos anteriores.
    for posicao in [9, 10]:
        soma = sum(int(cpf[i]) * (posicao + 1 - i) for i in range(posicao))
        digito = soma * 10 % 11 % 10
        if digito != int(cpf[posicao]):
            raise ValidationError(mensagem)
