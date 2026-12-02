# Análise estática com SonarQube Cloud

Por solicitação do responsável, o backend e o frontend são analisados pelo SonarQube Cloud para atender à etapa 3 do trabalho de Implantação e Entrega de Software. O diagnóstico inicial deverá ser preservado para a comparação exigida na etapa 7. Essas etapas são distintas dos itens do enunciado de vacinação transcrito em [instrucoes-projeto.md](instrucoes-projeto.md).

## Configuração

- Organização: `heitor-barbosa`.
- Projeto: `heitor-barbosa_sistema-vacinacao`.
- [Painel do projeto](https://sonarcloud.io/dashboard?id=heitor-barbosa_sistema-vacinacao).
- Arquivo de configuração: [sonar-project.properties](../sonar-project.properties).
- Execução: job **SonarQube — backend e frontend** do [workflow de CI/CD](../.github/workflows/ci-cd.yml).

O scanner usa o histórico Git completo (`fetch-depth: 0`) e executa no runner do GitHub. Seu job aguarda os jobs de backend e frontend, baixa os relatórios de cobertura publicados por eles e verifica se os arquivos existem e não estão vazios. O scanner não repete os testes nem inicia bancos ou containers.

O escopo de produção é `backend/` e `frontend/src/`. Os arquivos `backend/**/tests.py`, `frontend/src/**/*.test.js`, `frontend/src/**/*.test.jsx` e `frontend/src/test-setup.js` são classificados como testes e excluídos do escopo de produção para evitar contagem dupla. As migrations são excluídas por representarem o histórico de geração e evolução do esquema; dependências, ambientes virtuais, caches e builds também ficam de fora. A configuração Python considera a versão 3.12 usada na CI. Documentação e infraestrutura fora desses diretórios não fazem parte deste diagnóstico.

## Pré-requisitos no Sonar e no GitHub

1. Importar o repositório no SonarQube Cloud com as chaves acima.
2. Desativar **Automatic Analysis** em **Administration → Analysis Method** e usar a análise pelo GitHub Actions. Os dois modos não devem funcionar juntos.
3. Gerar um token com permissão de análise e cadastrá-lo no repositório do GitHub em **Settings → Secrets and variables → Actions**, como secret `SONAR_TOKEN`. O valor nunca deve ser salvo no código ou nos documentos.
4. Conferir no Sonar a branch principal e o suporte do plano para as branches e PRs que serão analisados. O nome da branch principal no Sonar deve corresponder à branch escolhida no GitHub; inicializar sua análise antes de analisar PRs destinados a ela.

O responsável informou que realizou a configuração da conta e cadastrou o secret. A validade do token, o plano e a configuração remota só estarão confirmados após a primeira execução pela CI.

## Execução e limites

Após revisão, commit e push autorizados pelo responsável, o workflow executa em pushes para `main` e `develop` e em PRs destinadas a essas branches. Também pode ser acionado manualmente pela aba **Actions → CI/CD → Run workflow**, em uma branch que contenha esta configuração.

PRs de forks não executam o job Sonar porque não recebem o secret. Nos demais eventos, falhas de autenticação ou do scanner fazem o job falhar; elas não são ignoradas. Os testes e o deploy mantêm suas dependências existentes, sem depender do job Sonar.

Nesta etapa, o scanner envia o diagnóstico e não espera o resultado do Quality Gate para decidir o sucesso do job. Por isso, um job de análise bem-sucedido não significa que o Quality Gate foi aprovado: conferir o processamento e os resultados no painel do Sonar. O gate pode ser configurado como critério de aprovação em uma etapa posterior.

## Cobertura de testes

A primeira execução pela CI, no commit `e66c2e9`, enviou a análise estática sem relatórios de cobertura. O Quality Gate reprovou por receber 0% de cobertura do código novo, abaixo dos 80% exigidos. Esse valor não representava uma medição dos testes existentes. A configuração foi ampliada para gerar e importar os relatórios; a nova medição deve ser registrada separadamente daquela execução inicial.

- **Backend:** Coverage.py, instalado por `backend/requirements-dev.txt`, mede os testes com SQLite em memória. A configuração em [`.coveragerc`](../.coveragerc) usa caminhos relativos à raiz do repositório, inclui o backend e exclui testes, migrations e ambientes virtuais. O relatório XML é salvo em `backend/coverage.xml`. Os testes com PostgreSQL continuam na CI, sem compor esse relatório.
- **Frontend:** `@vitest/coverage-v8`, na mesma versão do Vitest, mede o código JavaScript/JSX de `frontend/src/`, incluindo arquivos não executados, exceto os testes e seu setup. A configuração em [`vite.config.js`](../frontend/vite.config.js) gera `frontend/coverage/lcov.info`, com caminhos relativos à raiz do repositório.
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

Enviar os relatórios permite medir a cobertura real, mas não garante aprovação: se o código novo ficar abaixo dos 80% exigidos, será necessário avaliar e ampliar os testes. O limite do Quality Gate não foi reduzido e nenhum código de produção foi excluído adicionalmente do escopo do Sonar para obter aprovação.

## Evidências da etapa 3

Registrar o diagnóstico antes de corrigir os problemas apontados. Uma análise de PR costuma focar as mudanças; para o diagnóstico inicial do projeto, usar a análise completa da branch que contém a versão inicial acordada.

1. Registrar a tag inicial e seu hash (`git rev-parse <tag-inicial>`), a branch e o hash efetivamente analisado, a data, o link da execução no Actions e o link da análise no Sonar. Se a configuração estiver em um commit posterior à tag, explicar essa diferença e conferir se houve mudanças no código de produção.
2. Registrar o escopo, as exclusões, os perfis de regras por linguagem e o Quality Gate utilizados.
3. Salvar prints do resumo do projeto e dos problemas de backend e frontend, incluindo alguns exemplos com arquivo, regra, gravidade e impacto explicado pelo grupo.
4. Preencher a tabela abaixo com os valores efetivamente exibidos. A dívida técnica é uma estimativa de esforço da ferramenta, não tempo de trabalho medido.

| Indicador | Análise inicial | Análise final |
| --- | --- | --- |
| Commit analisado e data | A registrar | A registrar |
| Problemas de manutenção / code smells | A registrar | A registrar |
| Problemas de confiabilidade | A registrar | A registrar |
| Problemas de segurança | A registrar | A registrar |
| Security hotspots a revisar | A registrar | A registrar |
| Dívida técnica estimada | A registrar | A registrar |
| Duplicação (%) | A registrar | A registrar |
| Cobertura medida, total e do código novo (%) | A registrar após importar relatórios | A registrar |
| Linhas de código analisadas | A registrar | A registrar |

Para a etapa 7, repetir a análise após as refatorações, mantendo o escopo e os perfis de regras. Registrar mudanças nas regras ou no analisador que possam afetar a comparação, além de funcionalidades acrescentadas entre as versões. Explicar as diferenças com exemplos das PRs de refatoração; não apenas comparar totais.

## Referências

- [Integração oficial com GitHub Actions](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/ci-based-analysis/github-actions-for-sonarcloud).
- [Action oficial do scanner](https://github.com/SonarSource/sonarqube-scan-action).
- [Análise automática e análise pela CI](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/concepts).
- [Cobertura de Python no Sonar](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/test-coverage/python-test-coverage).
- [Cobertura com Vitest](https://vitest.dev/guide/coverage.html).
