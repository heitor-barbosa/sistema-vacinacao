# SIGV — Relatório de manutenção de software

**Disciplina:** Manutenção de Software  
**Professor:** Jacson Rodrigues Barbosa  
**Grupo:** Brenner Rodrigues, Davi Augusto, Gabriel Tessarolo Helmer e Heitor Barbosa Souza  
**Repositório:** <https://github.com/heitor-barbosa/sistema-vacinacao>

## Introdução

O SIGV (Sistema Inteligente de Gestão da Vacinação) agenda vacinas e controla o estoque de doses. Ele tem uma API em Django, uma interface em React, um banco PostgreSQL e um bot do Telegram.

Este relatório mostra o que o grupo fez para que o sistema seja fácil de entender, corrigir e evoluir:

| Indicador | Resultado |
| ------------------------------ | ------------------------------ |
| Dívidas técnicas encontradas na leitura do código | 7, todas resolvidas |
| Achados da análise estática | De 17 para 2 |
| Testes automáticos | 154 |
| Cobertura de testes | 91,4% |
| Código duplicado | 1,1% |
| Nota de manutenibilidade no SonarQube | A, a melhor possível |

## Tipos de manutenção realizados

| Tipo | O que significa | Exemplo no projeto |
| ------------ | -------------------- | ------------------------------ |
| Corretiva | Corrigir defeitos | Teste do calendário que falhava no último dia do mês ([PR #22](https://github.com/heitor-barbosa/sistema-vacinacao/pull/22)) |
| Adaptativa | Ajustar a um novo ambiente | Execução em containers Docker, para funcionar em diferentes hospedagens ([PR #6](https://github.com/heitor-barbosa/sistema-vacinacao/pull/6)) |
| Perfectiva | Melhorar ou ampliar funções | Controle de estoque por lotes ([PR #21](https://github.com/heitor-barbosa/sistema-vacinacao/pull/21)) e bot do Telegram ([PR #41](https://github.com/heitor-barbosa/sistema-vacinacao/pull/41)) |
| Preventiva | Evitar problemas futuros | Refatoração das regras de agendamento ([PR #43](https://github.com/heitor-barbosa/sistema-vacinacao/pull/43)) |

## Leitura de código

Antes de alterar o código, o grupo leu o arquivo mais importante do sistema, `backend/vacinacao/services.py`, que reúne as regras de agendamento e estoque. Foram usadas duas técnicas:

- **Abstração passo a passo:** descrever o que cada bloco faz e comparar com a regra documentada.
- **Checklist:** avaliar nomes, tratamento de erros, acoplamento, desempenho e testes.

A leitura encontrou sete dívidas técnicas, que orientaram a refatoração.

## Refatoração

| Dívida encontrada | Técnica aplicada |
| ------------------------------ | ------------------------------ |
| A listagem de vacinas fazia duas consultas SQL por vacina | Consulta agregada: agora são duas no total |
| As regras de negócio dependiam do framework HTTP | Separação de camadas, com exceções próprias |
| Valores soltos no código | Constantes com nome (*Replace Magic Literal*) |
| Bloqueio dos lotes pouco legível | Extração de função (*Extract Function*) |
| A causa original dos erros de data era perdida | Encadeamento de exceções |
| Cada dose era gravada em um comando separado | Gravação em lote |
| Agendas antigas reservavam doses para sempre | Nova regra de não comparecimento |

### Exemplo: separação de camadas

Antes, a regra de negócio conhecia detalhes da resposta HTTP:

```python
class VacinaIndisponivel(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "vacina_indisponivel"
```

Depois, ela só informa o problema. A conversão para HTTP fica em outro arquivo, `erros_api.py`:

```python
class VacinaIndisponivel(Exception):
    pass
```

Assim, a regra pode ser usada fora da API, e uma mudança nas respostas não afeta o agendamento.

## Código limpo

- **Cada arquivo tem uma responsabilidade:** `models.py` descreve os dados, `serializers.py` valida, `services.py` aplica as regras e `views.py` responde às requisições.
- **Os nomes explicam a intenção:** por exemplo, `calcular_estoque`, `bloquear_lotes` e `dar_baixa`.
- **As funções são pequenas:** a complexidade ciclomática média é de 1,7 por função, segundo o SonarQube.
- **Os comentários explicam o motivo,** e não o que a linha faz. Muitos citam o código da regra de negócio, como RN06, que está descrita na documentação.
- **As situações são enumerações,** e não textos repetidos pelo código.
- **O código é simples por regra:** o arquivo `AGENTS.md` pede a solução mais simples e proíbe abstrações sem necessidade.

## Testes automáticos

Os testes permitem alterar o código e descobrir rapidamente se algo quebrou.

| Parte do sistema | Testes |
| --- | ---: |
| Backend | 105 |
| Frontend | 38 |
| Bot do Telegram | 11 |
| **Total** | **154** |

Eles cobrem até duas pessoas agendando a última dose ao mesmo tempo.

## Análise estática

O SonarQube Cloud analisa o código a cada push. Efeito das correções:

| Indicador | Antes | Depois |
| --- | ---: | ---: |
| Code smells | 6 | **0** |
| Bugs | 6 | **0** |
| Vulnerabilidades | 5 | **2** |
| **Total de achados** | **17** | **2** |
| Dívida técnica estimada | 30 min | **0 min** |

## Ferramentas

| Ferramenta | Como ajuda na manutenção |
| -------------------- | ---------------------------------------- |
| Git e GitHub | Guardam o histórico e permitem desfazer mudanças |
| GitHub Actions | Executa os testes e a análise a cada push |
| SonarQube Cloud | Aponta bugs, vulnerabilidades e dívida técnica |
| Coverage.py e Vitest | Mostram o que os testes ainda não cobrem |
| Migrations do Django | Registram cada mudança na estrutura do banco |
| Docker | Faz o sistema rodar da mesma forma em qualquer computador |
| Prometheus e Grafana | Mostram qual parte do sistema está lenta |

## Documentação

| Documento | Para que serve |
| ------------------------------ | ------------------------------ |
| `README.md` | Visão geral e execução |
| `docs/backend.md` e `docs/frontend.md` | Instalação e funcionamento de cada parte |
| `docs/modelo-dados.md` | Tabelas e justificativa de cada mudança |
| `docs/estoque-e-regras-agendamento.md` | Regras de negócio numeradas |
| `docs/planejamento.md` | Decisões tomadas, com data e motivo |
| `docs/implantacao.md` | Implantação e pipeline |
| `AGENTS.md` | Padrões de código do projeto |

## Boas práticas de trabalho

- **Issues** registram o que precisa ser feito e quem é o responsável.
- **Branches e pull requests** separam cada mudança e permitem a revisão do grupo.
- **Um modelo de pull request** pede o motivo da mudança e como ela foi verificada.
- **Commits padronizados** (*Conventional Commits*) indicam o tipo da mudança, como `feat`, `fix` ou `refactor`.
- **Tags de versão** (`v1.0.0` e `v2.0.0`) marcam estados conhecidos do sistema.
- **Dependências com versão fixa** evitam que uma atualização externa quebre o sistema.

## Como fazer uma alteração no futuro

1. Crie uma issue e uma branch para a mudança.
2. Leia a regra correspondente em `docs/`.
3. Altere o código e crie um teste para o novo comportamento.
4. Se mudar uma tabela, gere a migration com `python manage.py makemigrations`.
5. Execute os testes.
6. Atualize a documentação e abra uma pull request.
7. Faça o merge somente depois que a pipeline passar.

## Pendências conhecidas

Registrar o que falta também facilita a manutenção:

- Tratar os dois alertas de segurança restantes no SonarQube.
- Remover uma rota de login duplicada na API.
- Incluir o bot do Telegram na análise estática.
- Impedir o merge quando a pipeline falhar, com a proteção das branches no GitHub.

## Conclusão

O trabalho começou pela leitura do código e terminou com o código medido, testado e documentado. As sete dívidas encontradas foram resolvidas, e os achados da análise estática caíram de 17 para 2. Quem assumir o projeto terá testes para alterar com segurança e documentação para entender o motivo de cada regra.
