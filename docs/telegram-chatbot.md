# Chatbot do Telegram: instalação, configuração e uso

O bot fica em `telegram-chatbot/` e permite consultar, agendar e cancelar agendamentos pelo Telegram. As regras, o modelo de dados e as decisões estão em [contas-e-telegram.md](contas-e-telegram.md).

O bot é um programa Python separado que **só conversa com a API do sistema**, pelos endpoints `/api/bot/` descritos no [manual do backend](backend.md#endpoints-do-bot). Ele não acessa o banco de dados, e todas as regras de negócio continuam no backend.

## Arquivos

| Arquivo | Função |
| --- | --- |
| `bot.py` | Comandos, conversas e inicialização nos modos polling e webhook. |
| `api.py` | Funções que chamam a API, enviando a chave do bot e o chat, e transformam os erros em mensagens. |
| `formatacao.py` | Leitura de CPF, data e hora digitados e montagem dos textos enviados. |
| `config.py` | Leitura das variáveis do `.env`. |
| `tests.py` | Testes automatizados. |

Bibliotecas: `python-telegram-bot` (com o extra `webhooks`), que também instala o `httpx`, usado nas chamadas à API, e `python-dotenv`, o mesmo do backend. As versões exatas estão em `requirements.txt`.

## 1. Criar o bot no Telegram

1. No Telegram, abra uma conversa com **@BotFather**, a conta oficial com o selo de verificação.
2. Envie `/newbot`, informe o nome exibido (por exemplo, `SIGV Vacinação`) e o username, que precisa terminar em `bot` (por exemplo, `sigv_vacinacao_bot`).
3. Guarde o **token** informado. Ele dá controle total sobre o bot: não o coloque em arquivos versionados. Se ele vazar, gere outro com `/revoke` no @BotFather.

Não é preciso configurar comandos no @BotFather: o bot registra o menu de comandos ao iniciar.

## 2. Instalação

Requer Python 3.12 ou superior. Em `telegram-chatbot/`:

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

## 3. Configuração

Gere uma chave para a comunicação entre o bot e o backend:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Coloque a **mesma** chave em `BOT_API_KEY` no `telegram-chatbot/.env` e no `backend/.env`. Reinicie o backend depois de alterar o `.env` dele.

| Variável | Configuração |
| --- | --- |
| `TELEGRAM_BOT_TOKEN` | Token entregue pelo @BotFather. |
| `TELEGRAM_MODO` | `polling` no desenvolvimento; `webhook` na hospedagem. |
| `TELEGRAM_WEBHOOK_URL` | Somente webhook: URL pública com HTTPS, por exemplo `https://seu-dominio/telegram/webhook`. |
| `TELEGRAM_WEBHOOK_SECRET` | Somente webhook: segredo que o Telegram envia em cada requisição; o bot recusa as que não o trazem. |
| `TELEGRAM_WEBHOOK_PORTA` | Somente webhook: porta em que o bot recebe as requisições. Padrão `8080`. |
| `API_URL` | Endereço da API, com `/api`. Padrão `http://127.0.0.1:8000/api`. |
| `BOT_API_KEY` | A mesma chave do backend. |

### Polling ou webhook

- **Polling:** o bot mantém uma conexão aberta com o Telegram, que responde assim que chega uma mensagem. Funciona no computador local, sem endereço público.
- **Webhook:** o Telegram envia cada mensagem para a URL pública do bot. Exige domínio com HTTPS e, por isso, é usado na hospedagem. Ao iniciar, o bot registra a URL no Telegram.

O mesmo token não funciona nos dois modos ao mesmo tempo. Ao voltar para polling, o bot desfaz o webhook registrado.

## 4. Execução local

Com o backend em execução (`python manage.py runserver`), em outro terminal, em `telegram-chatbot/` com a venv ativa:

```bash
python bot.py
```

Abra o bot no Telegram, pelo username escolhido, e envie `/start`.

Para o primeiro teste:

1. Cadastre um paciente **com CPF** na tela Pacientes.
2. No bot, use `/cadastrar` e informe o CPF, a data de nascimento e uma senha.
3. Para testar como gestor, crie um Administrador com `python manage.py createsuperuser`, em `backend/`, e use `/entrar` no bot.

### Com Docker

O bot também roda como o serviço `telegram-bot` do `docker-compose.yml`, no perfil `telegram`, ao lado do banco, do backend e do frontend. A configuração fica no `.env` da raiz, conforme o [guia de implantação](implantacao.md#bot-do-telegram).

## 5. Comandos

| Comando | O que faz |
| --- | --- |
| `/start`, `/ajuda` | Mostra os comandos. |
| `/cadastrar` | Cria a conta do paciente: CPF, data de nascimento e senha. |
| `/entrar` | Entra com CPF e senha e vincula a conta ao chat. |
| `/sair` | Desfaz o vínculo do chat. |
| `/agendamentos` | Lista data, horário, vacina, dose e situação dos agendamentos. |
| `/agendar` | Escolha da vacina por botões, data e horário da primeira dose e confirmação. Gera todas as doses e reserva uma dose do estoque para cada uma. As vacinas sem estoque para todas as doses aparecem como indisponíveis e não podem ser escolhidas. |
| `/cancelar` | Lista as vacinas com doses agendadas e, após a confirmação, cancela todas as doses Agendado do esquema. |
| `/cancelar_operacao` | Interrompe a conversa em andamento. |

O paciente acessa somente os próprios agendamentos. Gestores e administradores informam o CPF do paciente no início de `/agendamentos`, `/agendar` e `/cancelar`.

O bot apaga do chat as mensagens que contêm senha. Datas são digitadas e exibidas como dd/mm/aaaa, e o CPF pode ser digitado com ou sem pontuação. O Telegram não permite desabilitar um botão; por isso, tocar em uma vacina indisponível apenas mostra um aviso. As recusas do backend, como data ou horário no passado ou vacina indisponível na data da primeira dose, são repassadas ao usuário com a mesma mensagem. Como o Telegram aceita mensagens de até 4096 caracteres, as listas de agendamentos mostram no máximo 20 itens e informam quantos ficaram de fora; a confirmação de agendamento e de cancelamento informa sempre o total de doses.

## 6. Testes

Em `telegram-chatbot/`, com a venv ativa:

```bash
python -m unittest tests
```

Os testes não acessam o Telegram nem o backend. Eles verificam a leitura de CPF, datas e horários, a formatação das mensagens, a marcação das vacinas indisponíveis, o agrupamento das doses para cancelamento, as chamadas à API (cabeçalhos, parâmetros e conversão dos erros em mensagens, inclusive com o sistema fora do ar) e o registro de todos os comandos.

Em 27/11/2026, as conversas também foram verificadas em uma simulação contra o backend real em PostgreSQL 16, com mensagens do Telegram simuladas: cadastro, entrada com senha errada e correta, agendamento com data passada e inválida, agendamento das três doses, consulta, cancelamento do esquema, saída e os fluxos do gestor.
