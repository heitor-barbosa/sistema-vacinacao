# Refatorações da leitura de código

A [leitura da etapa 2](../2/leitura-codigo-divida-tecnica.md) analisou o commit `c760670`. A tabela relaciona as dívidas daquela versão às mudanças na API do operador e do bot.

| Dívida | Técnica aplicada e efeito |
| --- | --- |
| DT-01 | Agregação no queryset. Uma consulta soma os lotes válidos e conta as reservas de todas as vacinas. A soma usa uma subconsulta para que duas agendas não dupliquem a quantidade de um lote. A listagem executa também uma atualização das faltas, independentemente da quantidade de vacinas. |
| DT-02 e DT-06 | Separação entre exceções de domínio e HTTP. O serviço sinaliza estoque insuficiente ou agenda inválida. O tratador do DRF mantém as respostas 409 e 400 e seus campos. O erro de limite de datas preserva a causa com `raise … from erro`. |
| DT-03 | Resolvida antes desta PR pela RN21. Ao consultar as agendas ou verificar as reservas, o sistema cancela as faltas após a tolerância de 30 minutos. |
| DT-04 | Substituição de literais por constantes simbólicas em `SituacaoValidade`. A API conserva os três valores de validade e o prazo de 30 dias. |
| DT-05 | Extração de função (*Extract Function*). O nome `bloquear_lotes` explicita o efeito da consulta dentro da transação. |
| DT-07 | Inserção em lote com `bulk_create`. A transação cria o esquema completo e devolve as agendas na ordem das doses com os IDs gerados. |

O teste de regressão da listagem usa duas vacinas, dois lotes e duas reservas. Ele confere os totais, a ordem e as duas consultas SQL. Os testes de vacinação e do bot exercitam as respostas da API. A CI também executa os testes com PostgreSQL, incluindo o agendamento concorrente.
