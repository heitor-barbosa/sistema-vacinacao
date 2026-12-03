from django.db import transaction

from contas.models import Conta


@transaction.atomic
def vincular_chat(conta, chat_id):
    # Um chat pertence a uma só conta: o vínculo anterior desse chat é desfeito.
    Conta.objects.filter(telegram_chat_id=chat_id).exclude(pk=conta.pk).update(telegram_chat_id=None)
    conta.telegram_chat_id = chat_id
    conta.save(update_fields=["telegram_chat_id"])
    return conta
