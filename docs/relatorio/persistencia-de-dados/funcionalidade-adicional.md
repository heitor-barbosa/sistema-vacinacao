# SIGV — Funcionalidade adicional: controle de estoque por lotes

**Disciplina:** Software para Persistência de Dados  
**Professor:** Elias Batista  
**Grupo:** Brenner Rodrigues, Davi Augusto, Gabriel Tessarolo Helmer e Heitor Barbosa Souza  
**Repositório:** <https://github.com/heitor-barbosa/sistema-vacinacao>

## O problema

O modelo original permite agendar qualquer quantidade de vacinas, mesmo sem doses para aplicar. O paciente só descobriria a falta no dia da vacinação. Também não havia como saber quais doses estavam perto de vencer.

## A funcionalidade

O sistema passou a controlar as doses por **lote**, cada um com número, fabricante, validade e quantidade.

1. **No agendamento**, cada dose agendada reserva uma unidade. Se não houver doses para todo o esquema da vacina, nada é agendado e o sistema informa a indisponibilidade.
2. **Na aplicação**, o sistema escolhe o lote válido que vence primeiro, desconta uma dose e registra o lote na agenda.
3. **No cancelamento**, a reserva é liberada para outro paciente.
4. **Se o paciente não comparecer**, a agenda é cancelada 30 minutos após o horário, e a dose volta a ficar disponível.

O estoque disponível é a soma das doses em lotes válidos menos as doses reservadas.

![Tela Estoque](imagens/estoque.png)

## Exemplo

Uma vacina de dose única tem um lote com apenas uma dose:

| Situação | Resultado | Doses disponíveis |
| ------------------------- | ------------------------------ | ----------- |
| Maria agenda | Aceito: a dose é reservada | 0 |
| João tenta agendar | Recusado: vacina indisponível | 0 |
| Maria cancela | A reserva é liberada | 1 |
| João agenda | Aceito: a dose é reservada | 0 |
| João é vacinado | O lote passa a ter zero doses | 0 |

## Impacto no banco de dados

Nenhuma tabela do MER foi removida. Foram criados uma tabela e um campo.

**Nova tabela `lotes`**

| Campo | Tipo | Regra |
| --------------- | --------------- | ------------------------------ |
| `id` | inteiro | Chave primária |
| `vacina_id` | inteiro | Chave estrangeira para `vacinas` |
| `numero` | varchar(30) | Único para cada vacina |
| `fabricante` | varchar(60) | Obrigatório |
| `validade` | date | Obrigatório |
| `quantidade` | inteiro | Maior ou igual a zero |

**Novo campo `lote_id` em `agendas`:** chave estrangeira para `lotes`, preenchida somente quando a vacina é aplicada. O banco impede excluir um lote que já foi usado.

As reservas não precisam de tabela: são as agendas com situação Agendado.

## Impacto na aplicação

- **Telas:** foi criada a tela Estoque. As telas Vacinas e Novo agendamento mostram as doses disponíveis, e a consulta de uma agenda realizada mostra o lote aplicado.
- **API:** foram criados os endpoints de lotes. O agendamento e a baixa passaram a verificar o estoque.
- **Acessos simultâneos:** o sistema bloqueia os lotes da vacina durante o agendamento. Assim, duas pessoas não reservam a mesma última dose.
- **Testes:** há testes automáticos para o cadastro de lotes, a reserva, a aplicação, o cancelamento e os agendamentos simultâneos.
