# SIGV — Sistema Inteligente de Gestão da Vacinação

O SIGV é um sistema web de agendamento de vacinas. Ele cadastra pacientes, alergias e vacinas, cria automaticamente os agendamentos de todas as doses, controla o estoque por lotes e tem um bot do Telegram para os pacientes.

Projeto acadêmico das disciplinas Software para Persistência de Dados, Manutenção de Software e Implantação e Entrega de Software.

## Como executar

A forma mais simples é com o Docker. Na raiz do repositório:

```bash
cp .env.example .env    # preencha DJANGO_SECRET_KEY e DB_PASSWORD
docker compose up -d --build
docker compose exec backend python manage.py createsuperuser
```

O último comando cria a conta de acesso e pede CPF, nome e senha. Depois, abra `http://localhost:8080` e entre com o CPF e a senha.

Outras opções:

- **Sem Docker:** siga os manuais do [backend](docs/backend.md) e do [frontend](docs/frontend.md).
- **Bot do Telegram:** é opcional. Veja o [manual do bot](docs/telegram-chatbot.md).
- **Prometheus e Grafana:** são opcionais. Veja a seção [Monitoramento](docs/implantacao.md#monitoramento).

## Funcionalidades

- Inclusão, exclusão, consulta e listagem de pacientes, vacinas, alergias e agendas.
- Criação automática de todas as doses, conforme a periodicidade e o intervalo da vacina.
- Agendas do dia, filtro por situação e baixa como realizada ou cancelada.
- Agendamentos de cada paciente, com data, situação, vacina e dose.
- Estoque por lotes: o agendamento reserva as doses, e a aplicação usa o lote válido que vence primeiro.
- Cancelamento automático da agenda quando o paciente não comparece.
- Login com a verificação "sou humano".
- Bot do Telegram para consultar, agendar e cancelar agendamentos.

## Tecnologias

| Parte | Tecnologias |
| --- | --- |
| Backend | Python 3.12, Django 5.2 e Django REST Framework |
| Banco de dados | PostgreSQL, acessado pelo Django ORM |
| Frontend | React, JavaScript e Vite |
| Bot | python-telegram-bot |
| Login | Cloudflare Turnstile, para a verificação "sou humano" |
| Implantação | Docker Compose, Gunicorn e Nginx |
| CI/CD e qualidade | GitHub Actions e SonarQube Cloud |
| Monitoramento | Prometheus e Grafana |

## Organização do repositório

```text
sistema-vacinacao/
├── backend/            # API: apps usuarios, vacinacao, contas e bot
├── frontend/           # telas em React
├── telegram-chatbot/   # bot do Telegram, que usa a API
├── monitoramento/      # configuração do Prometheus e do Grafana
├── docs/               # documentação, evidências e relatórios
├── .github/            # pipeline e modelo de pull request
└── docker-compose.yml  # sistema completo em containers
```

## Documentação

| Assunto | Documentos |
| --- | --- |
| Requisitos | [Enunciado](docs/instrucoes-projeto.md), [MER](docs/mer-vacinacao.png) e [planejamento](docs/planejamento.md) |
| Regras e dados | [Modelo de dados](docs/modelo-dados.md), [estoque e agendamento](docs/estoque-e-regras-agendamento.md) e [contas e Telegram](docs/contas-e-telegram.md) |
| Manuais | [Backend e API](docs/backend.md), [frontend](docs/frontend.md), [bot do Telegram](docs/telegram-chatbot.md) e [implantação e CI/CD](docs/implantacao.md) |

### Entregas por disciplina

| Disciplina | Documentos |
| --- | --- |
| Software para Persistência de Dados | [Relatório](docs/relatorio/persistencia-de-dados/relatorio.pdf), [Django ORM](docs/relatorio/persistencia-de-dados/framework-persistencia.pdf), [funcionalidade adicional](docs/relatorio/persistencia-de-dados/funcionalidade-adicional.pdf) e [manual de instalação](docs/relatorio/persistencia-de-dados/leitame.txt) |
| Manutenção de Software | [Relatório](docs/relatorio/manutencao-de-software/relatorio.pdf) |
| Implantação e Entrega de Software | [Relatório](docs/relatorio/implantacao-e-entrega/relatorio.pdf), [enunciado](docs/evidencias/enunciado-implantacao-e-entrega.pdf) e evidências abaixo |

Evidências de Implantação e Entrega de Software:

1. [Repositório e versão inicial](docs/evidencias/1/repositorio-e-versao-inicial.md)
2. [Leitura de código e dívida técnica](docs/evidencias/2/leitura-codigo-divida-tecnica.md)
3. [Análise estática](docs/evidencias/3/analise-estatica.md)
4. [Pipeline de CI/CD](docs/evidencias/4/pipeline-ci-cd.md)
5. [Refatorações em pull requests](docs/evidencias/5/refatoracoes-em-prs.md)
6. [Execução da CI/CD nas pull requests](docs/evidencias/6/execucao-ci-cd-nas-prs.md)
7. [Comparação da análise estática](docs/evidencias/7/comparacao-analise-estatica.md)
8. [Tag da versão final](docs/evidencias/8/tag-versao-final.md)
9. [Observabilidade](docs/evidencias/9/observabilidade.md)

Ainda faltam o vídeo de até 8 minutos, com o nome dos participantes, e a [hospedagem na AWS](https://github.com/heitor-barbosa/sistema-vacinacao/issues/48).

## Escopo

Os itens 1 a 6 do enunciado estão implementados. Para o Item 7, a funcionalidade proposta é o controle de estoque por lotes.

Por decisão do responsável, o projeto também recebeu recursos que não estão no enunciado:

- **24/11/2026:** contas de acesso, CPF do paciente e bot do Telegram.
- **02/12/2026:** login na plataforma, para os operadores que aplicam as vacinas.
- **03/12/2026:** acesso do paciente, que vê somente os próprios agendamentos e as vacinas tomadas.

As demais funcionalidades listadas no [planejamento](docs/planejamento.md) são apenas referência e dependem de nova decisão.

## Testes e CI/CD

Em `backend/`, com a venv ativa. Os testes usam um banco temporário em memória:

```bash
python manage.py test config usuarios vacinacao contas bot --settings=config.test_settings
```

Em `frontend/`:

```bash
npm test
```

A cada push, o GitHub Actions executa os testes, a análise do SonarQube Cloud e a construção das imagens Docker. Na `main`, também publica as imagens e aciona o deploy, quando a hospedagem estiver configurada. Veja o [guia de implantação](docs/implantacao.md#2-pipeline-de-cicd).

## Contribuições

Antes de implementar, leia o [enunciado](docs/instrucoes-projeto.md) e os [padrões do projeto](AGENTS.md). Use o [modelo de pull request](.github/pull_request_template.md) e Conventional Commits, como em `docs: documenta os requisitos do projeto`.
