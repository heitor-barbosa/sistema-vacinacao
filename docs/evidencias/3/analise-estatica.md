# Análise estática com SonarQube Cloud

O projeto usa o SonarQube Cloud para analisar a qualidade do código do backend e do frontend. Este documento apresenta a configuração da ferramenta e o diagnóstico inicial da etapa 3 de Implantação e Entrega de Software. Os resultados serão comparados com uma nova análise após as refatorações, na etapa 7.

## Configuração

- Organização: `heitor-barbosa`.
- Projeto: `heitor-barbosa_sistema-vacinacao`.
- [Painel do projeto](https://sonarcloud.io/dashboard?id=heitor-barbosa_sistema-vacinacao).
- Arquivo de configuração: [sonar-project.properties](../../../sonar-project.properties).
- Execução: job **SonarQube — backend e frontend** do [workflow de CI/CD](../../../.github/workflows/ci-cd.yml).

O scanner executa no GitHub Actions com o histórico Git completo (`fetch-depth: 0`). O job aguarda os testes e o build, baixa os relatórios de cobertura do backend e do frontend e verifica se os arquivos existem e contêm dados antes de iniciar a análise.

O escopo de produção é `backend/` e `frontend/src/`. Os arquivos `backend/**/tests.py`, `frontend/src/**/*.test.js`, `frontend/src/**/*.test.jsx` e `frontend/src/test-setup.js` são classificados como testes e excluídos do escopo de produção para evitar contagem dupla. As migrations são excluídas por representarem o histórico de geração e evolução do esquema; dependências, ambientes virtuais, caches e builds também ficam de fora. A configuração Python considera a versão 3.12 usada na CI. Documentação e infraestrutura fora desses diretórios não fazem parte deste diagnóstico.

## Pré-requisitos no Sonar e no GitHub

1. Importar o repositório no SonarQube Cloud com as chaves acima.
2. Desativar **Automatic Analysis** em **Administration → Analysis Method** e usar a análise pelo GitHub Actions. Os dois modos não devem funcionar juntos.
3. Gerar um token com permissão de análise e cadastrá-lo no repositório do GitHub em **Settings → Secrets and variables → Actions**, como secret `SONAR_TOKEN`. O valor nunca deve ser salvo no código ou nos documentos.
4. Conferir no Sonar a branch principal e o suporte do plano para as branches e PRs que serão analisados. O nome da branch principal no Sonar deve corresponder à branch escolhida no GitHub; inicializar sua análise antes de analisar PRs destinados a ela.

## Execução e limites

O workflow executa em pushes para `main` e `develop` e em PRs destinadas a essas branches. Também pode ser acionado pela aba **Actions → CI/CD → Run workflow**.

PRs de forks não executam o job Sonar porque não recebem o secret `SONAR_TOKEN`. Falhas de autenticação ou do scanner reprovam o job. A publicação das imagens e o deploy dependem dos testes e do build, sem depender do resultado do Sonar.

O job termina após enviar a análise. O Quality Gate é processado separadamente no Sonar e deve ser conferido no painel do projeto.

## Cobertura de testes

A CI gera relatórios de cobertura durante os testes e os disponibiliza ao scanner como artefatos da mesma execução.

- **Backend:** Coverage.py, instalado por `backend/requirements-dev.txt`, mede os testes com SQLite em memória. A configuração em [`.coveragerc`](../../../.coveragerc) usa caminhos relativos à raiz do repositório, inclui o backend e exclui testes, migrations e ambientes virtuais. O relatório XML é salvo em `backend/coverage.xml`. Os testes com PostgreSQL continuam na CI, sem compor esse relatório.
- **Frontend:** `@vitest/coverage-v8`, na mesma versão do Vitest, mede o código JavaScript/JSX de `frontend/src/`, incluindo arquivos não executados, exceto os testes e seu setup. A configuração em [`vite.config.js`](../../../frontend/vite.config.js) gera `frontend/coverage/lcov.info`, com caminhos relativos à raiz do repositório.
- **Transferência:** os jobs publicam os artefatos `cobertura-backend` e `cobertura-frontend`. O job Sonar baixa os dois na mesma execução do workflow e importa os caminhos definidos em `sonar-project.properties`. Artefatos ausentes fazem o job falhar.

Os relatórios e os dados locais de cobertura são ignorados pelo Git. Coverage.py é dependência de desenvolvimento; a imagem de produção continua instalando apenas `backend/requirements.txt`.

Para gerar cobertura localmente, a partir da raiz, com o ambiente virtual do backend preparado:

```bash
backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt
backend/.venv/bin/python -m coverage run backend/manage.py test <modulo-ou-teste> --settings=config.test_settings
backend/.venv/bin/python -m coverage xml
```

Para o frontend, em `frontend/`, após `npm ci`:

```bash
npm run test:coverage -- src/utils.test.js
```

Escolher apenas os módulos ou arquivos afetados e executar as verificações sequencialmente. Os comandos acima geram relatórios parciais para validar a configuração local. A CI executa todos os testes do backend e do frontend e gera os relatórios usados no Sonar. O script do frontend limita a execução a um worker.

O Quality Gate exige pelo menos 80% de cobertura do código novo. Quando o resultado fica abaixo desse limite, é necessário avaliar os trechos sem cobertura e ampliar os testes.

## Evidências da etapa 3

### Versão analisada

A análise inicial corresponde ao commit `723df71`, que reúne Telegram, contas com CPF, estoque e login dos operadores com Turnstile. Esse estado do código é a referência para avaliar as refatorações na etapa 7.

| Identificação | Valor |
| --- | --- |
| Branch analisada | `main` |
| Commit | `723df713b24dce5a5fdd01fd6a831086565564ac` |
| Funcionalidades integradas | Telegram, contas com CPF, estoque e login dos operadores com Turnstile — PR #41 |
| Data da análise no Sonar | 02/12/2026, 23:25:55 — `America/Sao_Paulo` (03/12/2026, 02:25:55 UTC) |
| ID da análise | `4ce07c59-6433-4136-91b3-31d5d8707b42` |
| Execução no Actions | [#47019429828](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47019429828), concluída com sucesso |
| Período da pipeline | 02/12/2026, 23:24:25 a 23:27:43 — `America/Sao_Paulo` |
| Scanner | SonarScanner CLI `8.5.0.16571`, action `SonarSource/sonarqube-scan-action@v8` |
| Perfis usados | `Sonar way core`, para Python, JavaScript, CSS e Docker, confirmados pelo log |
| Quality Gate | `Sonar way` — **reprovado** por confiabilidade e segurança do código novo |

O [histórico do Sonar](historico-sonar.json) e o log do scanner identificam o commit `723df71` como a revisão analisada na `main`.

A tag `v1.0.0`, criada na etapa 1, identifica o commit `c760670a6e68ad50faec6c0c9da921fd3473ba8c`. Como essa versão antecede as integrações, a comparação da análise estática usa o commit `723df71`.

### Escopo e método

O diagnóstico reúne as métricas, as condições do Quality Gate, o histórico da análise e os **17 achados abertos** da `main`, obtidos pela API pública do Sonar. Os logs do Actions identificam os perfis usados e a leitura dos relatórios XML e LCOV. As linhas indicadas nos achados correspondem ao commit analisado.

O escopo abrange `backend/` e `frontend/src/`, incluindo os apps `backend/contas/` e `backend/bot/` e o Dockerfile do backend. **O serviço `telegram-chatbot/` está fora da análise estática e da cobertura importada no Sonar**, embora seus testes sejam executados pela CI.

O Sonar informa a definição de código novo `previous_version`, com referência em 30/11/2026, 19:41:37 no horário de São Paulo. A versão do projeto está como `not provided`. Por isso, a comparação da etapa 7 deve usar também os totais e os IDs dos achados, sem depender somente do recorte de código novo.

### Resultado consolidado

| Indicador | Análise inicial | Análise final |
| --- | --- | --- |
| Commit e data | `723df71` — 02/12/2026 | A registrar na etapa 7 |
| Code smells (`code_smells`) | **6** | A registrar |
| Dívida técnica de manutenção (`sqale_index`) | **30 minutos** | A registrar |
| Classificação de manutenção (`sqale_rating`) | A | A registrar |
| Razão de dívida técnica (`sqale_debt_ratio`) | 0,0%, conforme arredondamento do Sonar; não significa dívida zero | A registrar |
| Bugs (`bugs`) | 6 | A registrar |
| Alertas classificados como vulnerabilidades (`vulnerabilities`) | 5 | A registrar |
| Security hotspots | 0 | A registrar |
| Total de achados abertos consultados | 17 | A registrar |
| Duplicação total | 1,1% | A registrar |
| Cobertura total | 91,3% | A registrar |
| Cobertura do código novo | 88,3% | A registrar |
| Cobertura de linhas | 92,5% | A registrar |
| Cobertura de condições/desvios | 87,4% | A registrar |
| Linhas executáveis / não cobertas | 1.512 / 113 | A registrar |
| Linhas de código (`ncloc`) | 2.939 | A registrar |
| Quality Gate | Reprovado | A registrar |

A dívida técnica de manutenção é estimada em **30 minutos**, com 5 minutos por code smell. Essa métrica representa o esforço de correção calculado pelo Sonar e considera apenas os achados de manutenção. A classificação A indica uma proporção baixa de dívida em relação ao tamanho do código.

### Code smells e dívida técnica

Todos os seis code smells pertencem à regra `javascript:S9379`: uso de `autoFocus` que pode prejudicar acessibilidade e previsibilidade da navegação. A API apresenta gravidade legada `MAJOR`; nos impactos, informa manutenção `LOW` e confiabilidade `MEDIUM`. São classificações distintas do mesmo achado, preservadas no inventário.

| ID | Arquivo e linha no commit inicial | Regra | Dívida estimada |
| --- | --- | --- | --- |
| SM01 | `frontend/src/pages/Agendas.jsx:135` | `javascript:S9379` | 5 min |
| SM02 | `frontend/src/pages/Alergias.jsx:80` | `javascript:S9379` | 5 min |
| SM03 | `frontend/src/pages/Estoque.jsx:162` | `javascript:S9379` | 5 min |
| SM04 | `frontend/src/pages/Login.jsx:35` | `javascript:S9379` | 5 min |
| SM05 | `frontend/src/pages/Pacientes.jsx:103` | `javascript:S9379` | 5 min |
| SM06 | `frontend/src/pages/Vacinas.jsx:94` | `javascript:S9379` | 5 min |
| **Total** | **6 ocorrências** | | **30 min** |

A correção recomendada é avaliar a remoção do foco automático e verificar a navegação por teclado e a abertura dos formulários.

### Outros achados do diagnóstico

A regra `javascript:S9011` aponta seis botões de formulário sem o atributo `type` explícito. O Sonar classifica as ocorrências como `BUG`, com gravidade legada `MAJOR`, impacto de confiabilidade `MEDIUM` e esforço estimado de 2 minutos cada. A correção recomendada é declarar o tipo de cada botão conforme sua função no formulário.

| ID | Arquivo e linha | Ocorrência |
| --- | --- | --- |
| B01 | `frontend/src/pages/Agendas.jsx:155` | Botão de salvar agendamento sem `type` explícito |
| B02 | `frontend/src/pages/Alergias.jsx:82` | Botão de salvar alergia sem `type` explícito |
| B03 | `frontend/src/pages/Estoque.jsx:171` | Botão de salvar lote sem `type` explícito |
| B04 | `frontend/src/pages/Login.jsx:38` | Botão de entrar sem `type` explícito |
| B05 | `frontend/src/pages/Pacientes.jsx:126` | Botão de salvar paciente sem `type` explícito |
| B06 | `frontend/src/pages/Vacinas.jsx:105` | Botão de salvar vacina sem `type` explícito |

O Sonar classifica os cinco alertas abaixo como `VULNERABILITY`. Cada um exige avaliação do contexto para confirmar o risco e definir a correção adequada.

| ID | Arquivo e linha | Regra | Gravidade legada / impacto de segurança | Achado e avaliação necessária |
| --- | --- | --- | --- | --- |
| V01 | `backend/Dockerfile:11` | `docker:S8541` | `MAJOR` / `MEDIUM` | Instalação sem restringir a pacotes binários; avaliar a possibilidade de execução de scripts de instalação. |
| V02 | `backend/Dockerfile:11` | `docker:S8544` | `MAJOR` / `MEDIUM` | Verificar se a instalação usa versões fixas para todas as dependências resolvidas. O `requirements.txt` fixa versões; avaliar se a instalação precisa também de hashes ou outras garantias de reprodutibilidade. |
| V03 | `backend/Dockerfile:13` | `docker:S6470` | `CRITICAL` / `HIGH` | Cópia recursiva do contexto para a imagem. Conferir o conteúdo e o `.dockerignore`, que já exclui `.env` e ambientes virtuais. |
| V04 | `backend/config/settings.py:29` | `python:S4502` | `CRITICAL` / `HIGH` | Ausência do middleware CSRF. Avaliar a necessidade dessa proteção considerando a autenticação por token no cabeçalho das requisições. |
| V05 | `frontend/src/api.js:18` | `jssecurity:S8475` | `MINOR` / `HIGH` | Gravação da sessão recebida da API no `localStorage`, sinalizada como possível envenenamento do armazenamento. Revisar validação dos dados, uso posterior e modelo de sessão. |

Os IDs SM01–SM06, B01–B06 e V01–V05 organizam as tabelas deste relatório. As chaves originais do Sonar, mensagens, status, regras, arquivos, linhas, esforços, impactos e fluxos estão no [JSON completo](achados-sonar.json). Cada item pode ser localizado pelo arquivo, linha e regra indicados na tabela.

### Por que o Quality Gate reprovou

| Condição sobre código novo | Exigido | Medido | Resultado |
| --- | --- | --- | --- |
| Classificação de confiabilidade | A | C | Reprovada |
| Classificação de segurança | A | B | Reprovada |
| Classificação de manutenção | A | A | Aprovada |
| Cobertura | Pelo menos 80% | 88,3% | Aprovada |
| Duplicação | No máximo 3% | 0% | Aprovada |
| Hotspots revisados | 100% | 100% | Aprovada |

O gate avaliou todas as condições configuradas e reprovou nas classificações de confiabilidade e segurança. A pipeline terminou com sucesso porque o job apenas envia a análise; o processamento do gate ocorre depois no Sonar.

### Evidências e uso no relatório

As evidências desta pasta preservam as respostas da API `https://sonarcloud.io/api/` para o projeto `heitor-barbosa_sistema-vacinacao`, na branch `main`:

| Arquivo | Conteúdo | Fonte |
| --- | --- | --- |
| [metricas-sonar.json](metricas-sonar.json) | Code smells, dívida técnica, cobertura e demais métricas | API `measures/component` |
| [quality-gate.json](quality-gate.json) | Condições, limites e resultado do gate | API `qualitygates/project_status` |
| [achados-sonar.json](achados-sonar.json) | Os 17 achados abertos, com regras, locais e estimativas | API `issues/search`, com `resolved=false` |
| [historico-sonar.json](historico-sonar.json) | Data, ID e commit da análise | API `project_analyses/search` |
| [scanner-e-testes-excertos.txt](scanner-e-testes-excertos.txt) | Perfis, revisão, relatórios de cobertura e resultados da execução | Log do GitHub Actions |

Os dados originais dos JSONs e os timestamps em UTC foram preservados. A lista de achados contém os 17 registros retornados pela consulta. As configurações do Sonar e da cobertura estão disponíveis no Git no commit `723df71`. O painel e as respostas da API acompanham a análise mais recente; estes arquivos devem ser mantidos como referência inicial.

A CI executou 99 testes do backend em SQLite, com um teste ignorado por depender de PostgreSQL, 99 em PostgreSQL, 35 testes do frontend e 11 do chatbot. O job Deploy registrou que a hospedagem ainda não estava configurada e encerrou sem implantar a aplicação.

Os cinco alertas de vulnerabilidade deste relatório se referem ao código analisado. Os riscos de dependências exibidos em outra seção do Sonar constituem um indicador separado.

A [leitura manual da etapa 2](../2/leitura-codigo-divida-tecnica.md) apresenta as dívidas identificadas por inspeção do código em uma versão anterior. Esses achados devem ser reavaliados no código atual e acompanhados separadamente da estimativa de 30 minutos do Sonar.

Na etapa 7, a análise será repetida após as refatorações para preencher a coluna de resultados finais. A comparação deve considerar os totais, as chaves dos achados e as mudanças de cada PR. Alterações no escopo, nos perfis de regras ou nas funcionalidades precisam ser registradas para explicar seu efeito nas métricas. As evidências iniciais devem ser preservadas e os resultados finais, salvos separadamente.

## Referências

- [Integração oficial com GitHub Actions](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/ci-based-analysis/github-actions-for-sonarcloud).
- [Action oficial do scanner](https://github.com/SonarSource/sonarqube-scan-action).
- [Análise automática e análise pela CI](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/concepts).
- [Cobertura de Python no Sonar](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/test-coverage/python-test-coverage).
- [Cobertura com Vitest](https://vitest.dev/guide/coverage.html).
