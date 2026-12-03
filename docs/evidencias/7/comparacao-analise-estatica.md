# Etapa 7 — Análise estática após as refatorações

Após a integração das refatorações, o SonarQube Cloud registrou **2 achados abertos, ante 17** na análise inicial. Os bugs e code smells zeraram. O Quality Gate permaneceu reprovado pela classificação de segurança do código novo. [Diagnóstico da etapa 3](../3/analise-estatica.md)

## Configuração

A análise usou a organização `heitor-barbosa`, o projeto `heitor-barbosa_sistema-vacinacao` e o job **SonarQube — backend e frontend** da CI. O escopo inclui `backend/` e `frontend/src/`, com os apps de contas e integração do bot e o Dockerfile do backend. Os testes são classificados separadamente. As migrations e o serviço `telegram-chatbot/` ficam fora do escopo. [Configuração do scanner](../../../sonar-project.properties) · [Workflow da CI/CD](../../../.github/workflows/ci-cd.yml)

## Cobertura de testes

O scanner importou o XML gerado pelo Coverage.py nos testes com SQLite e o LCOV gerado pelo Vitest. A CI registrou 100 testes do backend em SQLite, com um teste ignorado por depender de PostgreSQL, e 100 em PostgreSQL. Também passaram 37 testes do frontend e 11 do chatbot. [Execução no GitHub Actions](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47034669988) · [Log do scanner](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47034669988/job/144008289678)

## Evidências da etapa 7

### Versão analisada

| Identificação | Valor |
| --- | --- |
| Branch analisada | `main` |
| Commit | `a752bda5d958268341b03e61c31c219c0226e96b` |
| Alterações integradas | Refatorações de estoque e agendamento da #43 e tratamento dos achados do Sonar da #44 |
| Data da análise no Sonar | 03/12/2026, 01:23:17 — `America/Sao_Paulo` (04:23:17 UTC) |
| ID da análise | `0e6d6659-bf1f-4366-947d-a6979e1424fe` |
| Execução no Actions | [#47034669988](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47034669988), concluída com sucesso |
| Período da pipeline | 03/12/2026, 01:21:43 a 01:24:55 — `America/Sao_Paulo` |
| Scanner | SonarScanner CLI `8.5.0.16571`, action `SonarSource/sonarqube-scan-action@v8` |
| Perfis usados | `Sonar way core` para Python, JavaScript, CSS e Docker |
| Quality Gate | `Sonar way`, reprovado pela segurança do código novo |

O histórico do Sonar e o log do scanner apontam para a revisão integrada pela PR #45. [PR de integração](https://github.com/heitor-barbosa/sistema-vacinacao/pull/45) · [Dados da análise final](resultado-sonar.json)

### Escopo e método

As duas análises usam a `main`, os mesmos perfis e o mesmo escopo. A definição de código novo permaneceu em `previous_version`, com referência em 30/11/2026 às 19:41:37 no horário de São Paulo. A comparação cruza as chaves dos achados das duas consultas de ocorrências abertas e compara as métricas do projeto e as condições do Quality Gate. [Inventário inicial](../3/achados-sonar.json) · [Dados da análise final](resultado-sonar.json)

### Resultado consolidado

| Indicador | Análise inicial | Análise final |
| --- | ---: | ---: |
| Commit e data em São Paulo | `723df71` — 02/12/2026 | `a752bda` — 03/12/2026 |
| Code smells (`code_smells`) | 6 | 0 |
| Dívida técnica de manutenção (`sqale_index`) | 30 min | 0 min |
| Classificação de manutenção (`sqale_rating`) | A | A |
| Razão de dívida técnica (`sqale_debt_ratio`, valor arredondado pelo Sonar) | 0,0% | 0,0% |
| Bugs (`bugs`) | 6 | 0 |
| Alertas classificados como vulnerabilidades (`vulnerabilities`) | 5 | 2 |
| Security hotspots | 0 | 0 |
| **Total de achados abertos** | **17** | **2** |
| Duplicação total | 1,1% | 1,1% |
| Cobertura total | 91,3% | 91,4% |
| Cobertura do código novo | 88,3% | 89,8% |
| Cobertura de linhas | 92,5% | 92,7% |
| Cobertura de condições/desvios | 87,4% | 87,6% |
| Linhas executáveis / não cobertas | 1.512 / 113 | 1.544 / 113 |
| Linhas de código (`ncloc`) | 2.939 | 2.987 |
| Quality Gate | Reprovado | Reprovado |

### Code smells e dívida técnica

Os seis code smells de foco automático (`javascript:S9379`, SM01–SM06) saíram da lista de achados abertos após a remoção de `autoFocus` nos formulários. O esforço estimado de manutenção caiu de 30 para 0 minutos. [Refatorações da etapa 5](../5/refatoracoes-em-prs.md)

### Outros achados do diagnóstico

Os seis bugs de botões sem tipo explícito (`javascript:S9011`, B01–B06) saíram da lista após a declaração de `type="submit"`. Também deixaram de constar os alertas V01 (`docker:S8541`, instalação de pacotes binários), V03 (`docker:S6470`, cópia recursiva) e V04 (`python:S4502`, configuração de CSRF).

Os dois alertas abaixo mantiveram as chaves do inventário inicial. As linhas correspondem ao commit final.

| ID | Arquivo e linha | Regra | Gravidade legada / impacto de segurança | Situação após as mudanças |
| --- | --- | --- | --- | --- |
| V02 | `backend/Dockerfile:11` | `docker:S8544` | `MAJOR` / `MEDIUM` | O build usa versões fixas, instala apenas as entradas declaradas e verifica dependências com `pip check`. O Sonar manteve aberto o alerta de travamento das dependências resolvidas. |
| V05 | `frontend/src/api.js:35` | `jssecurity:S8475` | `MINOR` / `HIGH` | O cliente valida os campos da sessão antes de gravá-los. O Sonar continuou sinalizando a gravação no `localStorage`. |

### Resultado do Quality Gate

| Condição sobre código novo | Exigido | Inicial | Final | Resultado final |
| --- | --- | --- | --- | --- |
| Classificação de confiabilidade | A | C | A | Aprovada |
| Classificação de segurança | A | B | B | Reprovada |
| Classificação de manutenção | A | A | A | Aprovada |
| Cobertura | Pelo menos 80% | 88,3% | 89,8% | Aprovada |
| Duplicação | Até 3% | 0% | 0% | Aprovada |
| Hotspots revisados | 100% | 100% | 100% | Aprovada |

A segurança foi a única condição reprovada na análise final. A CI terminou com sucesso porque o job envia a análise ao Sonar e o Quality Gate é processado separadamente. As imagens foram publicadas no GHCR. O log do job Deploy registrou que a hospedagem ainda estava pendente de configuração. [Execução final](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47034669988)

### Fontes dos dados

O arquivo de evidência reúne as respostas da API do Sonar para as métricas (`measures/component`), os achados abertos (`issues/search`), o Quality Gate (`qualitygates/project_status`) e a revisão analisada (`project_analyses/search`). [Dados da análise final](resultado-sonar.json) · [Painel do SonarQube Cloud](https://sonarcloud.io/dashboard?id=heitor-barbosa_sistema-vacinacao)
