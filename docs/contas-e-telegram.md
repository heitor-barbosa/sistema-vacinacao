# Contas de acesso e chatbot do Telegram

> **Situação:** em implementação. A etapa 1 (contas e CPF no backend) foi concluída em 24/11/2026, e as etapas 2 (API do bot), 3 (CPF no frontend), 4 (bot, com manual em [telegram-chatbot.md](telegram-chatbot.md)) e 5 (Docker, Nginx e CI/CD) em 27/11/2026; a etapa 6 da [seção 8](#8-etapas-de-implementação) ainda não foram implementadas. As decisões em aberto estão na seção [9](#9-decisões-e-recomendações).

Em 24/11/2026, o responsável pelo projeto ampliou o escopo com um **chatbot do Telegram**, pelo qual os pacientes consultam, agendam e cancelam seus agendamentos. Para que o bot só mostre e altere os dados de quem tem permissão, o sistema passa a ter **contas de acesso** com senha. Essa ampliação não altera o enunciado original nem o Item 7, que continua reservado ao [estoque](estoque-e-regras-agendamento.md).

Decisões do responsável, todas de 24/11/2026:

- O bot **consulta, agenda e cancela** agendamentos.
- O paciente é identificado pelo **CPF**, que passa a fazer parte do cadastro. Os pacientes já cadastrados podem ficar sem CPF.
- **Conta de acesso e paciente são conceitos diferentes.** Toda pessoa que acessa o sistema tem uma conta, com a senha guardada como hash. Uma conta pode ou não estar ligada a um paciente.
- Os perfis são **Paciente**, que acessa só o próprio cadastro, e **Gestor**, um profissional de saúde que acessa **todos** os pacientes. Nesta etapa não há vínculo entre gestores e pacientes específicos.
- O **Administrador** é um gestor que também pode cadastrar novos gestores, por um endpoint da API.
- O próprio paciente cria a sua conta pelo bot.
- No bot, **cancelar um agendamento cancela todas as doses Agendado do mesmo esquema**. Só podem ser canceladas agendas com situação Agendado.
- O bot recebe as mensagens por **webhook** em produção e por **long polling** no desenvolvimento local. O modo é escolhido por variável de ambiente.
- A implementação é feita em duas fases. Na **Fase A**, entram as contas e o bot, que usa endpoints próprios e protegidos, e as telas web continuam como hoje, sem login. Na **Fase B**, ainda fora do escopo, entram o login no frontend e o fechamento de toda a API.

O código do bot fica na pasta `telegram-chatbot/`, na raiz do repositório.

## 1. Como funciona hoje

- A tabela `usuarios` do MER representa os **pacientes**, sem CPF e sem senha.
- Não há contas de acesso. A API aceita qualquer requisição (`AllowAny`), e `django.contrib.auth` não está instalado.
- A baixa (`POST /api/agendas/{id}/baixa/`) altera uma agenda por vez.

## 2. Nomes adotados

O MER chama de "usuários" as pessoas vacinadas, e essa tabela é preservada. Para evitar ambiguidade:

| Termo | Significado | Tabela |
| --- | --- | --- |
| **Paciente** | Pessoa vacinada, como no enunciado. | `usuarios` (MER) |
| **Conta** | Acesso ao sistema, com CPF e senha. | `contas` (nova) |

## 3. Regras de negócio

| Regra | Descrição |
| --- | --- |
| **RC01** | Todo paciente cadastrado a partir desta etapa informa um **CPF** válido e único. Os pacientes já cadastrados podem ficar sem CPF. |
| **RC02** | Toda conta tem CPF único, que serve de login, nome, perfil e senha. A senha é guardada apenas como **hash** (PBKDF2-SHA256 com salt, padrão do Django), que não pode ser revertido. |
| **RC03** | Os perfis são Paciente, Gestor e Administrador. Uma conta Paciente está ligada a exatamente um paciente. Contas Gestor e Administrador não precisam ser pacientes. |
| **RC04** | O paciente cria a conta pelo bot informando CPF, data de nascimento e senha. A conta só é criada se existir um paciente com aquele CPF e aquela data de nascimento e se ele ainda não tiver conta. |
| **RC05** | Só o Administrador cadastra contas Gestor, pela API, autenticado por token. O primeiro Administrador é criado pelo comando `createsuperuser` do Django. |
| **RC06** | Para usar o bot, a pessoa entra com CPF e senha. A conta fica vinculada àquele chat até o comando `/sair`. Cada conta fica vinculada a no máximo um chat; entrar por um novo chat desfaz o vínculo anterior. |
| **RC07** | O bot apaga do chat a mensagem que contém a senha logo depois de lê-la. |
| **RC08** | A conta Paciente consulta, agenda e cancela somente as agendas do próprio paciente. As contas Gestor e Administrador fazem o mesmo para qualquer paciente, informado pelo CPF. |
| **RC09** | O agendamento pelo bot usa a mesma regra de geração de doses e a mesma reserva de estoque do sistema ([RN04 e RN05](estoque-e-regras-agendamento.md#2-regras-de-negócio--estoque)), com as mesmas mensagens de recusa. |
| **RC10** | O cancelamento pelo bot só aceita uma agenda Agendado e cancela, com a data do dia em `data_situacao`, todas as agendas Agendado do mesmo esquema. As doses Realizado e Cancelado não mudam. |
| **RC11** | Nenhuma conta dá baixa como Realizado pelo bot; isso continua com o atendimento, pelas telas web. |
| **RC12** | O bot recusa agendamentos com data anterior a hoje e, para hoje, com horário anterior ao atual: *"A data e o horário do agendamento não podem estar no passado."* O agendamento pela web não muda. |
| **RC13** | **Decidida em 02/12/2026:** no `/agendar`, a vacina cujo estoque disponível hoje não cobre todas as doses do esquema aparece como *indisponível*; ao tocá-la, o bot só mostra um aviso, sem avançar. Se nenhuma vacina estiver disponível, o bot informa e encerra o fluxo. O bot não mostra quantidades de estoque nem o lote aplicado. Como o backend confere o estoque na data da primeira dose, a recusa por indisponibilidade ainda pode ocorrer e é repassada ao usuário. |

## 4. Impacto no banco de dados

As tabelas do MER são preservadas; as mudanças apenas acrescentam estruturas.

- **Novo campo `usuarios.cpf`:** `char(11)`, só com dígitos, opcional e único quando preenchido. A API exige o campo nos novos cadastros e valida os dígitos verificadores.
- **Nova tabela `contas`** (modelo `Conta`, novo app `contas`): `cpf` (login, único), `nome`, `perfil` (`Paciente`, `Gestor` ou `Administrador`), `password` (hash), `last_login`, `is_active`, `telegram_chat_id` (inteiro, opcional e único) e `usuario_id` (chave 1:1 opcional para `usuarios`). Define o modelo de usuário do Django (`AUTH_USER_MODEL`). Uma restrição no banco exige `usuario_id` para o perfil Paciente.
- **Apps do Django:** são instalados `django.contrib.auth`, `django.contrib.contenttypes` e `rest_framework.authtoken`, que cria a tabela de tokens usada pelo Administrador.

Excluir um paciente exclui a sua conta. Excluir uma conta preserva o paciente e as agendas.

## 5. Impacto na API

**Contas** (autenticação por token):

| Método | Rota | Descrição |
| --- | --- | --- |
| POST | `/api/contas/login/` | Recebe CPF e senha de uma conta Gestor ou Administrador e devolve o token. |
| POST | `/api/contas/gestores/` | Cadastra uma conta Gestor. Somente para Administrador. |

**Bot:** todas as rotas exigem o cabeçalho `X-Bot-Key`, com a chave secreta compartilhada entre o backend e o bot, e o cabeçalho `X-Telegram-Chat-Id`, pelo qual o backend identifica a conta vinculada ao chat. Uma classe de autenticação do DRF faz essa verificação.

| Método | Rota | Descrição |
| --- | --- | --- |
| POST | `/api/bot/cadastro/` | Cria a conta Paciente e a vincula ao chat (RC04). |
| POST | `/api/bot/entrar/` | Confere CPF e senha e vincula a conta ao chat (RC06). |
| POST | `/api/bot/sair/` | Desfaz o vínculo do chat. |
| GET | `/api/bot/conta/` | Nome e perfil da conta vinculada. |
| GET | `/api/bot/vacinas/` | Vacinas com o estoque disponível de cada uma (RC13). |
| GET | `/api/bot/agendas/` | Agendas do paciente; o gestor informa `?cpf=`. |
| POST | `/api/bot/agendas/` | Gera as doses de um agendamento (RC09). |
| POST | `/api/bot/agendas/{id}/cancelar/` | Cancela o esquema da agenda (RC10). |

Os endpoints atuais não mudam nesta fase. O cadastro de pacientes passa a exigir o CPF.

## 6. O bot (`telegram-chatbot/`)

Serviço Python separado, que **só se comunica com a API** e não acessa o banco. Usa a biblioteca `python-telegram-bot`, que oferece os dois modos de recebimento e o `ConversationHandler`, usado nos fluxos em várias etapas.

| Comando | Fluxo |
| --- | --- |
| `/start`, `/ajuda` | Apresenta o bot e os comandos. |
| `/cadastrar` | CPF → data de nascimento → senha → conta criada. |
| `/entrar` | CPF → senha → conta vinculada. |
| `/sair` | Desfaz o vínculo. |
| `/agendamentos` | Lista data, hora, vacina, dose e situação. O gestor informa antes o CPF do paciente. |
| `/agendar` | (Gestor: CPF do paciente) → vacina, por botões → data (dd/mm/aaaa) → hora (hh:mm) → confirmação → doses geradas. |
| `/cancelar` | Lista os esquemas com doses Agendado, por botões → confirmação → doses canceladas. |
| `/cancelar_operacao` | Interrompe o fluxo em andamento. |

As datas são exibidas como dd/mm/aaaa. Os erros devolvidos pela API são repassados ao usuário.

**Modos de recebimento** (`TELEGRAM_MODO`):

- `webhook`, usado em produção: o Telegram envia cada mensagem por HTTPS para `TELEGRAM_WEBHOOK_URL`. O Nginx do frontend encaminha o caminho `/telegram/` para o container do bot. O bot confere o cabeçalho de `TELEGRAM_WEBHOOK_SECRET` em cada requisição. Exige domínio público com HTTPS, portanto depende da hospedagem (D13).
- `polling`, usado no desenvolvimento: o bot mantém uma conexão aberta com o Telegram, que responde assim que chega uma mensagem. Não exige endereço público.

**Variáveis de ambiente do bot:** `TELEGRAM_BOT_TOKEN` (fornecido pelo @BotFather), `TELEGRAM_MODO`, `TELEGRAM_WEBHOOK_URL`, `TELEGRAM_WEBHOOK_SECRET`, `API_URL` e `BOT_API_KEY`. O backend recebe a mesma `BOT_API_KEY`.

## 7. Impacto nas telas e na implantação

- **Tela Pacientes:** campo CPF obrigatório no cadastro e coluna CPF na listagem.
- **Docker Compose:** novo serviço `telegram-bot`, com as variáveis acima no `.env`.
- **Nginx:** nova rota `/telegram/` para o bot.
- **CI/CD:** testes do bot e construção e publicação da sua imagem.

## 8. Etapas de implementação

1. **Contas e CPF (backend):** app `contas` com o modelo `Conta`, instalação do auth, campo `cpf` com validação, migrations, `createsuperuser`, login por token e cadastro de gestores. Testes.
2. **API do bot (backend):** autenticação por `X-Bot-Key` e chat, endpoints da seção 5, permissões por perfil (RC08) e cancelamento do esquema (RC10). Testes.
3. **Frontend:** campo e coluna CPF na tela Pacientes. Testes.
4. **Bot:** pasta `telegram-chatbot/`, cliente simples da API, comandos e conversas, os dois modos de recebimento. Testes das funções de formatação e do cliente da API.
5. **Implantação:** Dockerfile do bot, serviço no compose, rota no Nginx, variáveis no `.env.example` e job no CI/CD.
6. **Documentação:** [backend.md](backend.md), [frontend.md](frontend.md), [modelo-dados.md](modelo-dados.md), [implantacao.md](implantacao.md), README e um manual do bot (criação no @BotFather, configuração e execução).

## 9. Decisões e recomendações

| # | Questão | Recomendação | Alternativa |
| --- | --- | --- | --- |
| T01 | Como identificar o "mesmo esquema" no cancelamento, se as agendas não guardam de qual agendamento vieram? | **Decidida em 27/11/2026:** Considerar esquema todas as agendas Agendado do mesmo paciente e da mesma vacina. Quando a Fase 1 impedir dois esquemas da mesma vacina em andamento (RN13), essa identificação passa a ser exata. | Acrescentar às agendas um campo que identifique o agendamento que as gerou. |
| T02 | O cancelamento do esquema inteiro vale também para as telas web? | **Decidida em 27/11/2026:** Não. A baixa web continua individual, como exige o Item 5. | Acrescentar na web uma opção "Cancelar esquema". |
| T03 | Como os pacientes já cadastrados, sem CPF, passam a usar o bot, se a edição de pacientes não está habilitada? | **Decidida em 27/11/2026:** São dados fictícios, como as vacinas (D21); basta recadastrá-los com CPF. | Habilitar a edição só do CPF. |
| T04 | O bot aceita agendar em data passada? Hoje a API aceita. | **Decidida em 27/11/2026:** recusar, só nos endpoints do bot, data e horário anteriores ao momento atual (RC12). O agendamento pela web não muda. | Manter o comportamento atual. |
