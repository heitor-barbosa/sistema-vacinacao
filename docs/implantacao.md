# Implantação e CI/CD

O sistema será hospedado depois de pronto. A hospedagem será na AWS (decisão D13 do [planejamento](planejamento.md#3-decisões-pendentes)) e ainda não foi configurada. A implantação foi preparada de forma **portátil**: o sistema roda em containers Docker, que funcionam em qualquer servidor ou plataforma que aceite Docker, e o pipeline do GitHub Actions já testa, gera e publica as imagens. Para concluir, falta configurar a hospedagem e cadastrar os segredos indicados na [seção 5](#5-deploy-quando-a-hospedagem-for-escolhida).

## 1. Arquitetura implantada

```text
Navegador ──► frontend (Nginx) ──── /api/... ────► backend (Gunicorn + Django) ──► PostgreSQL
              • arquivos do React                   • API REST
              • encaminha /api ao backend           • aplica as migrations ao iniciar
              • encaminha /telegram/ ao bot                     ▲
                        │                                       │ /api/bot/...
                        ▼                                       │
Telegram ◄──────► telegram-bot (opcional) ──────────────────────┘
          polling: o bot busca as mensagens no Telegram
          webhook: o Telegram envia as mensagens por HTTPS a /telegram/webhook
```

- **Frontend:** o build do React é servido pelo Nginx, que também encaminha as requisições `/api/...` para o backend. O navegador acessa um único endereço, sem necessidade de CORS.
- **Backend:** a API Django é executada pelo Gunicorn. A cada inicialização, o container aplica as migrations pendentes antes de atender às requisições.
- **Banco:** PostgreSQL, em container (docker-compose) ou oferecido pela hospedagem.
- **Bot do Telegram (opcional):** container separado, que só se comunica com a API. No docker-compose, fica no perfil `telegram` e só é iniciado quando ativado no `.env` ([seção 3](#bot-do-telegram)). O uso está no [manual do bot](telegram-chatbot.md).

| Arquivo | Função |
| --- | --- |
| [backend/Dockerfile](../backend/Dockerfile) | Imagem da API: Python 3.12, dependências do `requirements.txt` e Gunicorn. |
| [frontend/Dockerfile](../frontend/Dockerfile) | Imagem do frontend: build com Node 24 e publicação com Nginx. |
| [frontend/nginx.conf.template](../frontend/nginx.conf.template) | Configuração do Nginx, com a porta e os endereços do backend e do bot vindos de variáveis de ambiente. |
| [telegram-chatbot/Dockerfile](../telegram-chatbot/Dockerfile) | Imagem do bot: Python 3.12 e dependências do `requirements.txt`. |
| [docker-compose.yml](../docker-compose.yml) | Sobe banco, backend, frontend e, opcionalmente, o bot juntos. |
| [monitoramento/](../monitoramento) | Configuração do Prometheus e do Grafana, com o dashboard. |
| [.env.example](../.env.example) | Variáveis do docker-compose. |
| [.github/workflows/ci-cd.yml](../.github/workflows/ci-cd.yml) | Pipeline de CI/CD. |

## 2. Pipeline de CI/CD

O pipeline fica em [.github/workflows/ci-cd.yml](../.github/workflows/ci-cd.yml) e é executado pelo GitHub Actions.

| Evento | O que é executado |
| --- | --- |
| Pull request para `main` ou `develop` | Testes do backend, do frontend e do bot, build do frontend e construção das imagens Docker, sem publicá-las. |
| Push em qualquer branch, exceto a `main` | O mesmo que no pull request. |
| Push na `main` (merge de PR) | Tudo o que é executado no pull request, mais a publicação das imagens no GitHub Container Registry (GHCR) e o job de deploy. |
| Manual (aba Actions, **Run workflow**) | O mesmo que no evento correspondente à branch escolhida. |

Jobs:

O job **SonarQube — backend e frontend** aguarda os jobs de backend e frontend e baixa seus relatórios de cobertura antes de executar a análise estática. Ele roda nos mesmos eventos do workflow, exceto PRs de forks, que não recebem o secret `SONAR_TOKEN`. O scanner não inicia a aplicação e não repete os testes. A publicação das imagens continua dependendo dos testes e do build, sem depender do Sonar. A configuração e o registro do diagnóstico inicial estão em [análise estática](evidencias/3/analise-estatica.md).

1. **Backend — testes:** instala `requirements-dev.txt` (dependências da aplicação e Coverage.py) e executa `pip check`, `manage.py check`, a verificação de migrations pendentes, os testes com SQLite em memória sob medição de cobertura e os mesmos testes em um **PostgreSQL real**, criado pelo próprio GitHub Actions. Gera `backend/coverage.xml` e o publica como artefato para o Sonar. A cobertura usa SQLite; os testes de integração com PostgreSQL continuam sendo executados separadamente.
2. **Frontend — testes e build:** `npm ci`, `npm run test:coverage` (Vitest com V8 e um worker) e `npm run build`. Publica `frontend/coverage/lcov.info` como artefato para o Sonar.
3. **Bot do Telegram — testes:** instala as dependências e executa `pip check` e os testes do bot, que não acessam o Telegram nem a API.
4. **Imagem Docker:** constrói as imagens do backend, do frontend e do bot. Na `main`, publica-as como `ghcr.io/heitor-barbosa/sistema-vacinacao-backend`, `ghcr.io/heitor-barbosa/sistema-vacinacao-frontend` e `ghcr.io/heitor-barbosa/sistema-vacinacao-telegram-chatbot`, com as tags `latest` e `sha-<commit>`.
5. **Deploy:** somente na `main`. Chama as URLs de deploy cadastradas nos segredos `DEPLOY_HOOK_BACKEND`, `DEPLOY_HOOK_FRONTEND` e `DEPLOY_HOOK_BOT`, todos opcionais. Enquanto elas não existirem, o job termina com sucesso e apenas avisa que a hospedagem ainda não foi configurada.

Se os testes falharem, as imagens não são construídas e nada é implantado.

**Recomendação para o repositório:** em *Settings → Branches*, proteger `main` e `develop`, exigindo pull request e a aprovação dos jobs *Backend — testes*, *Frontend — testes e build* e *Bot do Telegram — testes* antes do merge. Essa configuração é feita pelo dono do repositório no GitHub.

## 3. Executar o sistema completo com Docker

Serve para testar localmente o ambiente de produção e também para implantar em um servidor com Docker. Requer Docker com o Compose.

Na raiz do repositório:

```bash
cp .env.example .env
```

Edite o `.env` e preencha ao menos `DJANGO_SECRET_KEY` e `DB_PASSWORD`. Para gerar a chave:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Depois:

```bash
docker compose up -d --build
```

Na primeira vez, crie a conta de Administrador, usada no login e no cadastro de gestores pela API. O comando pede o CPF, o nome e a senha:

```bash
docker compose exec backend python manage.py createsuperuser
```

Abra `http://localhost:8080` e entre com essa conta. A API também responde nesse endereço, em `http://localhost:8080/api/`, e exige login.

| Ação | Comando |
| --- | --- |
| Ver os logs | `docker compose logs -f` |
| Parar | `docker compose down` |
| Parar e apagar os dados do banco | `docker compose down -v` |
| Atualizar depois de mudar o código | `docker compose up -d --build` |

### Bot do Telegram

O bot é opcional e não é iniciado por padrão. Para iniciá-lo junto com o sistema, preencha no `.env`:

```env
COMPOSE_PROFILES=telegram
TELEGRAM_BOT_TOKEN=<token do @BotFather>
BOT_API_KEY=<chave gerada>
TELEGRAM_MODO=polling
```

Depois, execute novamente `docker compose up -d --build`. O compose entrega a mesma `BOT_API_KEY` ao backend e ao bot. Para acompanhar o bot: `docker compose logs -f telegram-bot`.

No modo `polling`, o bot funciona inclusive no computador local. O modo `webhook` só funciona com o sistema publicado em um domínio com HTTPS. Nesse caso, defina:

```env
TELEGRAM_MODO=webhook
TELEGRAM_WEBHOOK_URL=https://<seu-domínio>/telegram/webhook
TELEGRAM_WEBHOOK_SECRET=<segredo gerado>
```

O Telegram envia as mensagens para esse endereço, e o Nginx do frontend as encaminha ao container do bot, que confere o segredo. O Nginx localiza o bot a cada requisição: sem o bot em execução, o sistema continua funcionando e apenas `/telegram/` responde com erro 502.

### Monitoramento

O Prometheus e o Grafana são opcionais e ficam no perfil `monitoramento`. Para iniciá-los junto com o sistema:

```bash
docker compose --profile monitoramento up -d --build
```

| Serviço | Endereço |
| --- | --- |
| Grafana | `http://localhost:3000`, com usuário e senha iniciais `admin` |
| Prometheus | `http://localhost:9090` |

Os dois só respondem no próprio computador. Para parar tudo, use `docker compose --profile monitoramento down`. Os gráficos precisam de algumas requisições à API para aparecer.

O backend expõe as medições em `/metrics`, sem login. O Nginx do frontend não publica esse endereço. Em uma hospedagem que exponha o backend diretamente, restrinja o acesso a ele: as medições mostram as rotas e os tempos de resposta, sem dados de pacientes.

Em um servidor, copie também a pasta `monitoramento/`. A métrica escolhida e os resultados estão na [evidência da etapa 9](evidencias/9/observabilidade.md).

Os dados do PostgreSQL ficam no volume `dados-postgres` e são preservados entre reinicializações. O `.env` da raiz é usado apenas pelo docker-compose; o desenvolvimento sem Docker continua usando `backend/.env` e `frontend/.env`, conforme os manuais do [backend](backend.md) e do [frontend](frontend.md).

## 4. Variáveis de ambiente

**Container do backend:**

| Variável | Descrição |
| --- | --- |
| `DJANGO_SECRET_KEY` | Obrigatória. Chave secreta gerada para o ambiente. |
| `DJANGO_DEBUG` | `False` em produção. |
| `DJANGO_ALLOWED_HOSTS` | Domínios pelos quais a API é acessada, separados por vírgula. No docker-compose, `backend` é incluído automaticamente. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Conexão com o PostgreSQL. |
| `PGSSLMODE` | Opcional. Use `require` se o PostgreSQL da hospedagem exigir SSL. É lida diretamente pelo driver do PostgreSQL. |
| `TURNSTILE_SECRET_KEY` | Obrigatória. Secret Key do widget do Cloudflare Turnstile ("sou humano" no login). Sem ela, todo login é recusado. Nunca versionar. |
| `CORS_ALLOWED_ORIGINS` | Necessária somente se o frontend acessar a API por outro domínio (ver [seção 5](#frontend-como-site-estático)). |
| `CSRF_TRUSTED_ORIGINS` | Origens completas autorizadas a enviar operações que alteram dados. Na AWS, configure `https://sigv-vacinacao.duckdns.org`, inclusive se o proxy usar um endereço interno para a API. |
| `DJANGO_COOKIE_SECURE` | Use `True` em produção com HTTPS. O valor padrão permite o Docker local por HTTP. |
| `DJANGO_COOKIE_SAMESITE` | O padrão é `Lax`. Use `None` com cookies Secure quando a API e a interface estiverem em sites diferentes e o navegador aceitar cookies nesse contexto. |
| `PORT` | Porta do Gunicorn. Padrão `8000`. Muitas hospedagens a definem automaticamente. |
| `GUNICORN_WORKERS` | Quantidade de processos. Padrão `2`. |
| `BOT_API_KEY` | Chave compartilhada com o bot. Vazia, os endpoints `/api/bot/` recusam todas as requisições. |

**Container do frontend:**

| Variável | Descrição |
| --- | --- |
| `API_UPSTREAM` | Endereço do backend, sem barra final. Padrão `http://backend:8000`; em uma hospedagem, por exemplo `https://api.exemplo.com`. |
| `PORT` | Porta do Nginx. Padrão `80`. |
| `BOT_UPSTREAM` | Endereço do bot, sem barra final, usado somente no modo webhook. Padrão `http://telegram-bot:8080`. |
| `VITE_API_URL` | Argumento de **build**, não de execução. Padrão `/api`, que usa o encaminhamento do Nginx. |
| `VITE_TURNSTILE_SITE_KEY` | Argumento de **build**. Site Key (pública) do widget do Turnstile. Vazia, usa a chave de teste da Cloudflare, que sempre aprova. No docker-compose vem de `TURNSTILE_SITE_KEY`; no CI, da variável do repositório `TURNSTILE_SITE_KEY` (**Settings → Secrets and variables → Actions → Variables**). |

**Container do bot:** as variáveis estão no [manual do bot](telegram-chatbot.md#3-configuração). No docker-compose, `API_URL` já aponta para `http://backend:8000/api` e a porta do webhook é `8080`.

## 5. Deploy quando a hospedagem for escolhida

Qualquer hospedagem escolhida precisa oferecer um PostgreSQL e executar os containers do backend e do frontend, além do bot, se ele for usado. Há dois caminhos preparados.

### Opção A — servidor com Docker

Para uma VPS, uma máquina da instituição ou outro servidor com Docker:

1. Instalar o Docker e copiar para o servidor o `docker-compose.yml` e um `.env` preenchido a partir do `.env.example`.
2. No `.env`, definir `BACKEND_IMAGE` e `FRONTEND_IMAGE` (e `BOT_IMAGE`, se usar o bot) com as imagens publicadas no GHCR e acrescentar o domínio do servidor a `DJANGO_ALLOWED_HOSTS`.
3. Se as imagens forem privadas, executar `docker login ghcr.io` com um token do GitHub com permissão `read:packages`.
4. Executar `docker compose pull` e `docker compose up -d --no-build`.
5. Para atualizar depois de um novo merge na `main`, repetir o passo 4. Esse passo pode ser automatizado por uma ferramenta de webhook no servidor, cadastrada em `DEPLOY_HOOK_BACKEND`.

O HTTPS pode ser oferecido por um proxy na frente da porta `APP_PORT`, conforme o servidor.

### Opção B — plataforma de containers

Para plataformas que executam imagens Docker e oferecem uma URL de deploy (*deploy hook*):

1. Criar o PostgreSQL na plataforma.
2. Criar o serviço do backend a partir da imagem `ghcr.io/heitor-barbosa/sistema-vacinacao-backend:latest`, com as variáveis da [seção 4](#4-variáveis-de-ambiente). `DJANGO_ALLOWED_HOSTS` deve conter o domínio público do backend.
3. Criar o serviço do frontend a partir da imagem `ghcr.io/heitor-barbosa/sistema-vacinacao-frontend:latest`, com `API_UPSTREAM` apontando para o endereço público do backend.
4. Se usar o bot, criar o serviço a partir da imagem `ghcr.io/heitor-barbosa/sistema-vacinacao-telegram-chatbot:latest`, com `API_URL` apontando para o endereço público da API e as demais variáveis do [manual do bot](telegram-chatbot.md#3-configuração). No modo webhook, `TELEGRAM_WEBHOOK_URL` pode usar o domínio público do próprio serviço do bot ou o do frontend, com `BOT_UPSTREAM` apontando para o bot.
5. No GitHub, em *Settings → Environments → producao*, cadastrar as URLs de deploy da plataforma nos segredos `DEPLOY_HOOK_BACKEND`, `DEPLOY_HOOK_FRONTEND` e, se houver bot, `DEPLOY_HOOK_BOT`.

A partir daí, cada merge na `main` testa, publica as imagens e atualiza o sistema hospedado.

### Frontend como site estático

Se a hospedagem servir o frontend como site estático, sem o container do Nginx, gere o build com o endereço completo da API (`VITE_API_URL=https://api.exemplo.com/api npm run build`) e acrescente a origem do frontend a `CORS_ALLOWED_ORIGINS` e `CSRF_TRUSTED_ORIGINS` no backend. Para o login por cookie, prefira hospedar frontend e API em subdomínios do mesmo site HTTPS.

### Visibilidade das imagens

Pacotes publicados no GHCR começam **privados**. Para que a hospedagem baixe as imagens, torne-os públicos nas configurações do pacote no GitHub ou informe à hospedagem um token com permissão `read:packages`.

## 6. Checklist do deploy

- [ ] Escolher a hospedagem (D13).
- [ ] Proteger as branches `main` e `develop` no GitHub.
- [ ] Criar o PostgreSQL e configurar as variáveis dos containers.
- [ ] Tornar as imagens acessíveis à hospedagem.
- [ ] Cadastrar `DEPLOY_HOOK_BACKEND` e `DEPLOY_HOOK_FRONTEND` (e `DEPLOY_HOOK_BOT`, se usar o bot) no ambiente `producao`.
- [ ] Se usar o bot: configurar o token, a `BOT_API_KEY` e o modo webhook com o domínio público, e enviar `/start` ao bot.
- [ ] Fazer um merge na `main` e conferir o job **Deploy**.
- [ ] Criar o widget do Turnstile no painel da Cloudflare com o domínio do sistema; cadastrar a Site Key na variável `TURNSTILE_SITE_KEY` do repositório e a Secret Key em `TURNSTILE_SECRET_KEY` do container da API.
- [ ] Criar as contas de operador com `python manage.py createsuperuser` no container da API.
- [ ] Verificar no endereço público: a tela de login carrega, o login abre o Início e `/api/vacinas/` sem login retorna 401.
- [ ] Registrar o endereço público no README e nos entregáveis.

Ficam a cargo da hospedagem escolhida: certificado HTTPS, domínio, backup do banco e monitoramento.
