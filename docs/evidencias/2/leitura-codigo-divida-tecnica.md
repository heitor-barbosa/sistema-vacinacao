# Leitura de código e dívida técnica

Passo 2 do Projeto Final de Implantação e Entrega de Software: aplicar uma técnica de leitura de código em um ponto crucial do projeto e identificar a dívida técnica existente. Leitura feita em 30/11/2026 sobre a branch `develop` (commit `c760670`), antes da tag `1.0.0`.

## 1. Trecho escolhido

**Arquivo:** `backend/vacinacao/services.py`, com as funções que o chamam em `vacinacao/views.py` e `vacinacao/serializers.py`.

**Por que é crucial:** é o único lugar do sistema com regra de negócio própria. Nele estão:

| Função | Regra que implementa |
|---|---|
| `calcular_datas_das_doses` | Geração automática das doses a partir de `doses`, `periodicidade` e `intervalo` (enunciado, "Sobre as tabelas"). |
| `calcular_estoque` | Estoque em lotes, doses reservadas e estoque disponível (RN03 e RN04). |
| `criar_agendas` | Agendamento de todas as doses com verificação de estoque, em uma transação (RN05). |
| `consumir_lote` e `dar_baixa` | Baixa como Realizado ou Cancelado com a data do dia (Item 5) e consumo do lote que vence primeiro (RN06). |

Um erro aqui afeta o agendamento, o estoque, a lista do dia e a consulta do paciente ao mesmo tempo.

## 2. Técnica aplicada

**Abstração passo a passo (*stepwise abstraction*)**, complementada por um **checklist**.

1. Ler cada função de baixo para cima, descrevendo em uma frase o que cada bloco faz.
2. Juntar as frases em uma especificação da função inteira ("o que o código realmente faz").
3. Comparar essa especificação com a regra documentada no enunciado e em [estoque-e-regras-agendamento.md](../../estoque-e-regras-agendamento.md).
4. Passar o checklist da seção 4 em cada função.

**Justificativa:** a abstração passo a passo serve para conferir se a implementação corresponde à especificação, que é exatamente o risco de um arquivo de regras de negócio. O checklist acrescenta os critérios de manutenibilidade que a abstração sozinha não cobre, como acoplamento, desempenho e testes.

## 3. Abstração passo a passo

### 3.1 `calcular_datas_das_doses(vacina, data)` — linhas 34 a 49

| Linhas | O que o bloco faz |
|---|---|
| 35–40 | Monta um dicionário que traduz a periodicidade (1 a 4) para o nome do argumento do `relativedelta`. |
| 41 | A primeira dose é a própria data informada. |
| 42–46 | Para cada dose seguinte *i*, soma `i × intervalo` unidades à **data da primeira dose**, e não à dose anterior. |
| 47–48 | Se a data passar do limite do Python, devolve erro de validação (HTTP 400). |

**Especificação abstraída:** "devolve a lista das N datas, em que a dose *i* fica em `data + i × intervalo × unidade`".

**Comparação com o requisito:** corresponde ao enunciado. Calcular sempre a partir da primeira dose evita o acúmulo de arredondamentos de fim de mês, por exemplo 31/01 → 28/02 → 31/03, em vez de 28/03. Os testes cobrem dias, semanas, meses, anos, fins de mês e bissextos.

### 3.2 `calcular_estoque(vacina, data)` — linhas 16 a 31

| Linhas | O que o bloco faz |
|---|---|
| 18–19 | Soma a quantidade dos lotes da vacina com validade maior ou igual à data. |
| 22 | Conta **todas** as agendas `Agendado` da vacina, de qualquer data, inclusive passadas. |
| 25 | Disponível = lotes − reservas, nunca negativo. |

**Especificação abstraída:** "estoque válido na data, menos todas as agendas ainda abertas da vacina".

**Comparação com o requisito:** corresponde a RN03 e RN04. Porém, uma agenda passada que nunca recebeu baixa continua reservando dose para sempre (ver DT-03).

### 3.3 `criar_agendas(...)` — linhas 52 a 74

| Linhas | O que o bloco faz |
|---|---|
| 52 | Abre uma transação: ou tudo é criado, ou nada. |
| 54 | Calcula as datas de todas as doses. |
| 58 | Bloqueia as linhas de lote da vacina (`select_for_update`). O `list()` serve só para forçar a execução da consulta. |
| 61–66 | Se o disponível na data da primeira dose não cobrir todas as doses, recusa com HTTP 409. |
| 68–73 | Cria uma agenda por dose, numerando a partir de 1, com um `INSERT` por dose. |

**Especificação abstraída:** "de forma atômica e serializada por vacina, verifica o estoque para o esquema completo e cria as N agendas".

**Comparação com o requisito:** corresponde a RN05, D14 e D24. A linha 58 é correta, mas pouco legível: um `list()` cujo resultado é descartado parece código morto para quem não conhece o padrão (ver DT-05).

### 3.4 `consumir_lote(vacina, data)` e `dar_baixa(agenda, situacao)` — linhas 77 a 110

| Linhas | O que o bloco faz |
|---|---|
| 80–83 | Bloqueia os lotes válidos na data com quantidade maior que zero e pega o que vence primeiro. |
| 84–89 | Se não houver lote, recusa com HTTP 400. |
| 91–93 | Desconta uma dose do lote e o devolve. |
| 96–101 | Em uma transação, relê a agenda com bloqueio e recusa a baixa se ela não estiver `Agendado`. |
| 103–105 | Se a baixa for Realizado, consome um lote e o registra na agenda. |
| 107–110 | Grava a situação e a data de hoje. |

**Especificação abstraída:** "uma agenda `Agendado` recebe baixa uma única vez, com a data de hoje; se for Realizado, consome uma dose do lote válido que vence primeiro, ou a baixa é recusada".

**Comparação com o requisito:** corresponde ao Item 5 e a RN06, D18 e D19. O bloqueio da agenda impede que duas baixas simultâneas descontem o estoque duas vezes, e há testes para isso (`test_nova_baixa_e_recusada_e_nao_desconta_de_novo`). As funções repetem o acoplamento ao DRF de DT-02 (linhas 86 e 101).

## 4. Checklist

| Pergunta | `calcular_datas` | `calcular_estoque` | `criar_agendas` | `consumir_lote` / `dar_baixa` |
|---|---|---|---|---|
| Faz o que a regra documentada pede? | ✅ | ⚠️ DT-03 | ✅ | ✅ |
| Nomes claros e função curta? | ✅ | ✅ | ⚠️ DT-05 | ✅ |
| Erros tratados corretamente? | ⚠️ DT-06 | ✅ | ✅ | ✅ |
| Depende só da camada de domínio? | ❌ DT-02 | ✅ | ❌ DT-02 | ❌ DT-02 |
| Desempenho adequado ao uso? | ✅ | ❌ DT-01 (quem chama) | ⚠️ DT-07 | ✅ |
| Existem testes? | ✅ | ✅ | ✅ | ✅ |

## 5. Dívidas técnicas identificadas

| ID | Local | Descrição | Tipo | Impacto | Prioridade | Como pagar |
|---|---|---|---|---|---|---|
| DT-01 | `serializers.py:19-23` | `VacinaSerializer.to_representation` chama `calcular_estoque` para cada vacina, com 2 consultas cada (problema N+1). **Medido:** `GET /api/vacinas/` com 6 vacinas faz **13 consultas** SQL (1 + 2 × 6). O total cresce com o número de vacinas. | Desempenho | Médio: latência da listagem cresce linearmente. | Média | Calcular os totais em uma única consulta com `annotate` no queryset da view. |
| DT-02 | `services.py:5-6, 11-13, 48, 63, 86, 101` | A camada de serviço depende do DRF (`APIException`, `ValidationError`, `status.HTTP_409`). A regra de negócio fica acoplada ao HTTP e não pode ser reutilizada fora da API, por exemplo no bot do Telegram previsto, sem levar o DRF junto. | Design (acoplamento) | Baixo hoje, médio com o Telegram. | Média | Levantar exceções de domínio próprias e convertê-las em respostas HTTP na view. |
| DT-03 | `services.py:22` | Agendas `Agendado` com data passada (sem baixa) continuam reservando dose para sempre. **Medido** no banco local: 2 agendas nessa situação. | Regra / dados | Médio: o estoque disponível fica subestimado com o tempo. | Média | Decidir com o responsável: contar só reservas de hoje em diante, ou exibir as pendências para baixa. |
| DT-04 | `serializers.py:10-11, 64` | Valores fixos: prazo de 30 dias (`DIAS_VENCE_EM_BREVE`) e textos de situação da validade como strings soltas (`"Valido"`, sem acento, diferente dos demais textos). | Código | Baixo. | Baixa | Usar `TextChoices`, como em `Agenda.Situacao`. |
| DT-05 | `services.py:58` | `list(Lote.objects.select_for_update()...)` executa a consulta só pelo efeito colateral do bloqueio. Correto, mas pouco claro; depende do comentário para ser entendido. | Legibilidade | Baixo. | Baixa | Extrair para uma função com nome explícito, como `bloquear_lotes(vacina)` (*Extract Method*). |
| DT-06 | `services.py:47-48` | `raise ValidationError(...)` dentro de `except` sem `from`, o que perde a causa original no traceback. Será apontado por ferramentas de análise estática (Pylint W0707). | Código | Baixo. | Baixa | `raise ... from erro`. |
| DT-07 | `services.py:69-73` | Um `INSERT` por dose. Vacinas com 5 doses geram 5 idas ao banco. | Desempenho | Baixo. | Baixa | Avaliar `bulk_create` (exige conferir o retorno dos IDs no SQLite e no PostgreSQL). |

### Dívidas já pagas

Na primeira leitura, feita sobre o commit `f6687fa`, a baixa ainda não consumia o estoque, aceitava qualquer situação de origem e não tinha testes dessas transições. A `develop` já corrige isso com `consumir_lote` e a validação da situação em `dar_baixa` (RN06, D18 e D19), acompanhadas de testes. Esses pontos ficam registrados aqui como dívida identificada e paga, não como pendência.

## 6. Resumo

- **7 dívidas em aberto:** 3 de prioridade média e 4 de baixa.
- O núcleo das regras (geração das doses, reserva no agendamento e consumo na baixa) está correto e coberto por testes.
- As dívidas se concentram no **cálculo de estoque fora do serviço** (DT-01, DT-03) e no **acoplamento e legibilidade do serviço** (DT-02, DT-05, DT-06).
- As dívidas DT-01, DT-02, DT-04, DT-05 e DT-06 são candidatas às refatorações do passo 5, porque não mudam o comportamento.
- A dívida DT-03 envolve regra de negócio e depende de decisão do responsável antes da correção.
- A análise estática do passo 3 deve confirmar ou complementar esta lista; DT-06, por exemplo, deve aparecer no relatório da ferramenta.
