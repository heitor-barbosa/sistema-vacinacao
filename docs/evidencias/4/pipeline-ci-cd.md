# Etapa 4 — Pipeline de CI/CD

A pipeline do GitHub Actions valida o backend, o frontend e o chatbot, constrói suas imagens Docker e publica os artefatos da `main` no GitHub Container Registry (GHCR). A implantação está preparada para ser acionada por hooks da hospedagem.

## Evidências

- [Workflow e histórico de execuções](https://github.com/heitor-barbosa/sistema-vacinacao/actions/workflows/ci-cd.yml).
- [Configuração do workflow na versão analisada](https://github.com/heitor-barbosa/sistema-vacinacao/blob/723df713b24dce5a5fdd01fd6a831086565564ac/.github/workflows/ci-cd.yml).
- [Execução na main — #47019429828](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47019429828), commit `723df71`, em 02/12/2026 às 23:24, horário de São Paulo: testes, build, análise estática e publicação das três imagens concluídos com sucesso.
- [Execução na develop — #47021183280](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47021183280), commit `b76f2e3`, concluída com sucesso.
- [Log do job Deploy](https://github.com/heitor-barbosa/sistema-vacinacao/actions/runs/47019429828/job/143957944601): registra que a hospedagem ainda não estava configurada. O job encerrou sem implantar a aplicação.

## Sequência e justificativa

Backend, frontend e chatbot são testados em jobs separados. A construção das imagens depende da aprovação dos três. Na `main`, as imagens são publicadas e o job de deploy pode chamar a hospedagem. Assim, uma falha nos testes ou no build impede a publicação.

| Comando ou ação | Finalidade e justificativa |
| --- | --- |
| `pip install -r requirements-dev.txt` no backend e `pip install -r requirements.txt` no chatbot | Instalar as dependências declaradas; o backend inclui Coverage.py para medir a cobertura dos testes. |
| `pip check`, `manage.py check` e `manage.py makemigrations --check --dry-run` | Detectar dependências incompatíveis, erros de configuração e alterações de modelos sem migrations antes de executar os testes. |
| `coverage run backend/manage.py test config usuarios vacinacao contas bot --settings=config.test_settings` | Executar os testes do backend em SQLite em memória e medir a cobertura, sem depender do banco de desenvolvimento. |
| `python manage.py test config usuarios vacinacao contas bot` | Repetir os testes em PostgreSQL, o banco usado pela aplicação, para verificar sua integração. |
| `npm ci`, `npm run test:coverage` e `npm run build` | Instalar as versões do lockfile, testar o frontend com um worker e conferir a geração dos arquivos de produção. |
| `python -m unittest tests` | Testar o chatbot com as chamadas ao Telegram e à API simuladas, evitando dependência de serviços externos. |
| `coverage xml`, transferência dos relatórios e action do Sonar | Gerar e importar XML e LCOV para registrar a qualidade e a cobertura do backend e do frontend. O scanner aguarda esses relatórios. |
| `docker/build-push-action` e `docker/metadata-action` | Construir os serviços em imagens reproduzíveis e identificá-las pelo commit. Na `main`, publicar as tags `latest` e `sha-<commit>` no GHCR. |
| `curl --fail --silent --show-error -X POST` para os deploy hooks | Solicitar a atualização dos serviços na hospedagem e fazer o comando falhar se o hook retornar erro HTTP. |

As imagens e o deploy dependem dos testes e do build. O Quality Gate do Sonar é conferido separadamente e não bloqueia esses jobs na configuração atual.

## Métodos escolhidos

**Integração Contínua:** os pushes para `main` e `develop` e as PRs destinadas a essas branches executam as verificações automaticamente. O GitHub Actions mantém código, pipeline e resultados no mesmo repositório.

**Entrega Contínua por imagens Docker:** os commits aprovados na `main` geram imagens versionadas no GHCR, prontas para implantação. Docker mantém o empacotamento dos três serviços independente da plataforma de hospedagem.

**Implantação Contínua preparada:** após a configuração dos hooks, um push aprovado na `main` pode atualizar automaticamente os serviços hospedados. O envio ao hook apenas solicita o deploy; a aplicação em execução deve ser conferida na hospedagem.

## Situação da etapa

Os testes, o build e a publicação das imagens estão comprovados pelas execuções acima. Para concluir a exigência de subida da aplicação, falta configurar a hospedagem e os secrets `DEPLOY_HOOK_BACKEND` e `DEPLOY_HOOK_FRONTEND` (e `DEPLOY_HOOK_BOT`, se utilizado), executar o deploy e registrar o endereço da aplicação em funcionamento. O procedimento está no [guia de implantação](../../implantacao.md#5-deploy-quando-a-hospedagem-for-escolhida).

Os gatilhos atuais cobrem pushes para `main` e `develop` e atualizações de PRs abertas para essas branches. Pushes para outras branches sem PR aberto ficam fora da execução automática. Para atender literalmente a cada push em qualquer branch, será necessário ampliar o gatilho `push`.
