# Análise estática com SonarQube Cloud

Por solicitação do responsável, o backend e o frontend são analisados pelo SonarQube Cloud para atender à etapa 3 do trabalho de Implantação e Entrega de Software. O diagnóstico inicial deverá ser preservado para a comparação exigida na etapa 7. Essas etapas são distintas dos itens do enunciado de vacinação transcrito em [instrucoes-projeto.md](instrucoes-projeto.md).

## Configuração

- Organização: `heitor-barbosa`.
- Projeto: `heitor-barbosa_sistema-vacinacao`.
- [Painel do projeto](https://sonarcloud.io/dashboard?id=heitor-barbosa_sistema-vacinacao).
- Arquivo de configuração: [sonar-project.properties](../sonar-project.properties).
- Execução: job **SonarQube — backend e frontend** do [workflow de CI/CD](../.github/workflows/ci-cd.yml).

O scanner usa o histórico Git completo (`fetch-depth: 0`) e executa no runner do GitHub, sem instalar ferramentas na máquina do desenvolvedor ou iniciar bancos e containers. O job não precisa instalar as dependências da aplicação ou executar seu build para esta análise de Python e JavaScript.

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

Não há coleta ou importação de cobertura nesta configuração. O Sonar não executa os testes nem calcula cobertura sozinho; a ausência de relatórios não demonstra ausência de testes. A cobertura não deve ser apresentada como resultado medido desta etapa.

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
| Linhas de código analisadas | A registrar | A registrar |

Para a etapa 7, repetir a análise após as refatorações, mantendo o escopo e os perfis de regras. Registrar mudanças nas regras ou no analisador que possam afetar a comparação, além de funcionalidades acrescentadas entre as versões. Explicar as diferenças com exemplos das PRs de refatoração; não apenas comparar totais.

## Referências

- [Integração oficial com GitHub Actions](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/ci-based-analysis/github-actions-for-sonarcloud).
- [Action oficial do scanner](https://github.com/SonarSource/sonarqube-scan-action).
- [Análise automática e análise pela CI](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/concepts).
