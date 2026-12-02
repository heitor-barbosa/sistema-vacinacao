# Backend: instalação, configuração e API

## Escopo desta etapa

API dos itens 1 a 6 do [enunciado](instrucoes-projeto.md). O frontend React está descrito no [manual do frontend](frontend.md). Do estoque de vacinas, candidato à funcionalidade adicional do Item 7 e [especificado](estoque-e-regras-agendamento.md), já estão disponíveis o cadastro de lotes, a reserva de estoque no agendamento e o consumo do lote na baixa Realizado.

Há três apps de domínio: `usuarios` (pacientes e alergias), `vacinacao` (vacinas e agendas) e `contas` (contas de acesso). O app `bot` não tem tabelas: reúne os endpoints usados pelo chatbot do Telegram. Os "usuários" do MER são os pacientes. As contas de acesso, com os perfis Paciente, Gestor e Administrador, foram acrescentadas para o chatbot do Telegram, conforme [contas-e-telegram.md](contas-e-telegram.md). Nesta fase, somente os endpoints de contas e do bot exigem autenticação; os demais continuam abertos, como usados pelo frontend. Não há Django Admin.

Os endpoints permitem inclusão, exclusão e consulta, conforme o CRUD obrigatório do enunciado. PUT e PATCH não estão habilitados; alteração é opcional no trabalho. A baixa é feita por um endpoint específico.

## Organização das views e URLs

As views usam as classes genéricas do DRF: `ListCreateAPIView` para listagem e inclusão, `RetrieveDestroyAPIView` para consulta e exclusão, `ListAPIView` para as agendas do dia e `GenericAPIView` para a baixa. As duas listagens reutilizam a função `get_agendas_queryset` no próprio `vacinacao/views.py`, que valida os filtros, aplica cada filtro em uma etapa e define a ordenação por situação. A view do dia acrescenta o filtro pela data atual.

Cada endpoint é declarado com `path()` nos arquivos `usuarios/urls.py`, `vacinacao/urls.py`, `contas/urls.py` e `bot/urls.py`, incluídos sob o prefixo `/api/` em `config/urls.py`. Não são utilizados ViewSets nem routers. A geração das doses, a baixa e o cancelamento do esquema pelo bot ficam em `vacinacao/services.py`.

## Pré-requisitos

- Python 3.12 ou superior compatível com o Django 5.2.
- PostgreSQL 14 ou superior instalado e acessível.
- Banco e usuário PostgreSQL criados manualmente pelo responsável pelo projeto.

As versões exatas das dependências estão em `backend/requirements.txt`.

## Instalação

No terminal, a partir da raiz do repositório:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Se a venv já existir, basta ativá-la. Os comandos deste manual usam Linux/macOS.

## Configuração do ambiente

Em uma cópia nova do projeto, crie o arquivo local de configuração:

```bash
cp -n .env.example .env
python -c 'import secrets; print(secrets.token_urlsafe(50))'
```

Copie a chave gerada para `DJANGO_SECRET_KEY` no `.env`. Se já houver um `.env`, edite-o preservando sua configuração.

| Variável | Configuração |
| --- | --- |
| `DJANGO_SECRET_KEY` | Chave gerada localmente. |
| `DJANGO_DEBUG` | `True` no desenvolvimento; `False` na implantação. |
| `DJANGO_ALLOWED_HOSTS` | Hosts separados por vírgula, sem protocolo, por exemplo `localhost,127.0.0.1`. |
| `DB_NAME` | Nome do banco PostgreSQL criado manualmente, por exemplo `vacinacao`. |
| `DB_USER` | Usuário PostgreSQL com permissão para criar as tabelas nesse banco. |
| `DB_PASSWORD` | Senha desse usuário. |
| `DB_HOST` | Endereço do servidor PostgreSQL, por exemplo `localhost`. |
| `DB_PORT` | Porta do PostgreSQL, normalmente `5432`. |
| `CORS_ALLOWED_ORIGINS` | Origens do frontend separadas por vírgula, com protocolo e porta, sem barra final. |
| `BOT_API_KEY` | Chave secreta compartilhada com o bot do Telegram. Vazia, os endpoints `/api/bot/` recusam todas as requisições. |

O exemplo de CORS permite `http://localhost:5173` e `http://127.0.0.1:5173`; ajuste para a porta usada pelo React. Isso não define a ferramenta de build do frontend.

O `.env` é lido de `backend/`, independentemente do diretório do terminal. Variáveis já definidas no ambiente têm prioridade. O arquivo local e a venv são ignorados pelo Git; apenas `.env.example` é versionado.

A configuração padrão sempre usa PostgreSQL. Não há substituição automática por SQLite na aplicação.

## Preparação das tabelas e execução

Depois de criar o banco manualmente e preencher o `.env`, execute em `backend/`, com a venv ativa:

```bash
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Para criar o primeiro Administrador, que cadastra os gestores, execute uma vez:

```bash
python manage.py createsuperuser
```

O comando pede o CPF (somente os 11 dígitos), o nome e a senha, com no mínimo oito caracteres.
`createsuperuser` cria uma conta de operador; repita o comando para cada pessoa que vai usar o sistema. Não há cadastro de operadores pela tela.

`migrate` cria as tabelas no banco existente; não cria o banco PostgreSQL. As migrations iniciais já estão versionadas. Durante a implementação desta etapa, nenhum banco PostgreSQL foi criado e nenhuma migration foi aplicada nele.

A API estará disponível em `http://127.0.0.1:8000/api/`. Esse prefixo não possui uma página inicial; utilize um dos endpoints abaixo. As respostas são JSON.

## Testes sem PostgreSQL

Em `backend/`, execute:

```bash
<<<<<<< HEAD
python manage.py test usuarios vacinacao contas bot --settings=config.test_settings
=======
python manage.py test config usuarios vacinacao --settings=config.test_settings
>>>>>>> 5b8d3813f29ae0f240d1b12b97d58f030259c652
python manage.py makemigrations --check --dry-run --settings=config.test_settings
python -m pip check
```

Os testes usam exclusivamente SQLite em memória. O Django aplica as migrations nesse banco temporário e o descarta ao terminar. Esses comandos não conectam ao PostgreSQL do `.env` nem criam bancos nele. Não use `config.test_settings` para executar a aplicação real.

<<<<<<< HEAD
A suíte cobre cadastros, CPF dos pacientes, contas de acesso (hash da senha, login por token e cadastro de gestores), endpoints do bot (chave, vínculo do chat, permissões por perfil, recusa de data e horário passados e cancelamento do esquema), alergias dos pacientes, geração das doses em todas as periodicidades, fins de mês, anos bissextos, rollback em falha, filtros, ordenação do dia, baixa e exclusões em cascata. Para os lotes, cobre cadastro, ordenação, filtro, restrições de quantidade e de número único, classificação da validade e a recusa de exclusão de lote utilizado. Para a reserva no agendamento, cobre a reserva de todas as doses sem alterar os lotes, a recusa sem agendas parciais, a validade na data da primeira dose, a liberação da reserva ao cancelar ou excluir e os campos de estoque das vacinas. Para o consumo na baixa, cobre a escolha do lote válido que vence primeiro, ignorando vencidos e zerados, a recusa sem lote válido, a baixa Cancelado sem alterar os lotes, a recusa de nova baixa sem novo desconto, a exclusão de agenda realizada sem devolver a dose e o lote nas consultas de agenda.
=======
A suíte cobre o login dos operadores (acesso recusado sem token, login, senha incorreta, verificação humana recusada e logout) e a conferência com a Cloudflare (aprovada, negada, sem resposta, sem token e sem chave), cadastros, alergias dos pacientes, geração das doses em todas as periodicidades, fins de mês, anos bissextos, rollback em falha, filtros, ordenação do dia, baixa e exclusões em cascata. Para os lotes, cobre cadastro, ordenação, filtro, restrições de quantidade e de número único, classificação da validade e a recusa de exclusão de lote utilizado. Para a reserva no agendamento, cobre a reserva de todas as doses sem alterar os lotes, a recusa sem agendas parciais, a validade na data da primeira dose, a liberação da reserva ao cancelar ou excluir e os campos de estoque das vacinas. Para o consumo na baixa, cobre a escolha do lote válido que vence primeiro, ignorando vencidos e zerados, a recusa sem lote válido, a baixa Cancelado sem alterar os lotes, a recusa de nova baixa sem novo desconto, a exclusão de agenda realizada sem devolver a dose e o lote nas consultas de agenda. Para o não comparecimento, cobre o cancelamento após 30 minutos e em dias anteriores, a manutenção dentro da tolerância, a liberação da reserva, a recusa da baixa posterior e a preservação das agendas realizadas.
>>>>>>> 5b8d3813f29ae0f240d1b12b97d58f030259c652

O pipeline de CI executa, além desses comandos, a mesma suíte em um PostgreSQL real (`python manage.py test config usuarios vacinacao`, sem `--settings`). O teste de agendamentos simultâneos só roda nessa execução, porque o SQLite não tem bloqueio de linhas; no SQLite ele aparece como ignorado (`skipped`). Em 17/11/2026, ela foi executada com sucesso em PostgreSQL 16 dentro do container da API.

## Implantação

Na implantação, a API é executada pelo Gunicorn dentro de um container Docker, que aplica as migrations ao iniciar. A imagem é definida em `backend/Dockerfile`. Variáveis, `docker-compose.yml` e o passo a passo do deploy estão no [guia de implantação](implantacao.md). O `runserver` continua sendo usado apenas no desenvolvimento.

## Login dos operadores

Decisão do responsável em 02/12/2026, fora do enunciado original (issue #39). Somente os **operadores**, que aplicam as vacinas, acessam a plataforma. Os pacientes, que no enunciado ficam na tabela Usuários, continuam sendo apenas dados controlados pelos operadores.

As contas usam os usuários do próprio Django (`django.contrib.auth`) e os tokens do DRF (`rest_framework.authtoken`). Todos os endpoints exigem o cabeçalho `Authorization: Token {token}`; sem ele, ou com um token apagado, a resposta é 401.

| Método | Endpoint | Operação |
| --- | --- | --- |
| POST | `/api/login/` | Recebe `username`, `password` e `captcha` (token do widget "sou humano") e devolve `{"token": "...", "usuario": "..."}`. Verificação humana ou credenciais inválidas retornam 400. |
| POST | `/api/logout/` | Apaga o token do operador e retorna 204. A sessão deixa de valer em qualquer navegador. |

O token não expira sozinho; ele vale até o operador sair. As views ficam em `config/views.py` e os testes em `config/tests.py`.

### Verificação "sou humano" (Cloudflare Turnstile)

Também a pedido do responsável em 02/12/2026, o login tem uma verificação "sou humano" do **Cloudflare Turnstile**, gratuito. Antes de conferir usuário e senha, a API envia o token do widget e a chave secreta para o serviço de verificação da Cloudflare (`siteverify`). Se a Cloudflare não confirmar, não responder ou a chave secreta não estiver configurada, o login é recusado com 400:

```json
{"detail": "Não foi possível confirmar que você é humano. Refaça a verificação."}
```

A chave secreta fica em `TURNSTILE_SECRET_KEY`, no `.env`. O `.env.example` traz a **chave de teste** da Cloudflare, que sempre aprova, para o desenvolvimento e o CI funcionarem sem conta. Na hospedagem, use a chave real do widget criado no painel da Cloudflare (**Turnstile → Add widget**, modo *Managed*, com o domínio do sistema). A chave secreta nunca deve ser versionada. A consulta usa a biblioteca padrão do Python, sem dependência nova; os testes simulam a resposta da Cloudflare e não acessam a rede.

## Endpoints

Todas as rotas terminam com `/`. Não há paginação: as listagens retornam todos os registros correspondentes.

| Método | Endpoint | Operação |
| --- | --- | --- |
| GET / POST | `/api/alergias/` | Listar / cadastrar alergia. |
| GET / DELETE | `/api/alergias/{id}/` | Consultar / excluir alergia. |
| GET / POST | `/api/usuarios/` | Listar / cadastrar paciente. |
| GET / DELETE | `/api/usuarios/{id}/` | Consultar / excluir paciente e suas agendas. |
| GET / POST | `/api/vacinas/` | Listar / cadastrar vacina. |
| GET / DELETE | `/api/vacinas/{id}/` | Consultar / excluir vacina, seus lotes e suas agendas. |
| GET / POST | `/api/lotes/` | Listar em ordem de validade / cadastrar lote. |
| GET / DELETE | `/api/lotes/{id}/` | Consultar / excluir lote ainda não utilizado. |
| GET / POST | `/api/agendas/` | Listar / gerar os agendamentos de todas as doses, reservando o estoque. |
| GET / DELETE | `/api/agendas/{id}/` | Consultar / excluir apenas a agenda indicada. |
| GET | `/api/agendas/hoje/` | Listar agendas da data atual. |
| POST | `/api/agendas/{id}/baixa/` | Marcar como realizada ou cancelada. |
| POST | `/api/contas/login/` | Entrar como Gestor ou Administrador e obter o token. |
| POST | `/api/contas/gestores/` | Cadastrar uma conta Gestor (somente Administrador). |
| POST | `/api/bot/cadastro/` | Bot: criar a conta do paciente e vinculá-la ao chat. |
| POST | `/api/bot/entrar/` | Bot: entrar com CPF e senha e vincular a conta ao chat. |
| POST | `/api/bot/sair/` | Bot: desfazer o vínculo do chat. |
| GET | `/api/bot/conta/` | Bot: CPF, nome e perfil da conta vinculada. |
| GET | `/api/bot/vacinas/` | Bot: listar vacinas. |
| GET / POST | `/api/bot/agendas/` | Bot: listar / gerar os agendamentos do paciente. |
| POST | `/api/bot/agendas/{id}/cancelar/` | Bot: cancelar as doses Agendado do esquema. |

Todos exigem login (seção anterior). Consultas retornam HTTP 200, inclusões 201 e exclusões 204 sem corpo. Dados inválidos retornam 400 com os erros; IDs inexistentes retornam 404. Métodos não habilitados retornam 405. Um agendamento sem estoque disponível retorna 409.

### Alergias

POST `/api/alergias/`:

```json
{"nome": "Alergia a ovo"}
```

`nome` é obrigatório, com até 40 caracteres.

### Pacientes

POST `/api/usuarios/`:

```json
{
  "nome": "Maria Silva",
  "cpf": "52998224725",
  "data_nascimento": "2000-05-20",
  "sexo": "F",
  "logradouro": "Rua A",
  "numero": 10,
  "setor": "Centro",
  "cidade": "Goiânia",
  "uf": "GO",
  "alergias": [1, 2]
}
```

`cpf` é obrigatório nos novos cadastros, com os 11 dígitos sem pontuação, dígitos verificadores válidos e sem repetir o de outro paciente. Os pacientes cadastrados antes desse campo ficam com `cpf` nulo. Os IDs de alergias devem existir. `alergias` pode ser omitido ou ser `[]`. Os demais campos do exemplo são obrigatórios. `sexo` aceita `M` ou `F`; `uf` aceita uma das 27 siglas oficiais. A data de nascimento não pode ser futura. `numero` é numérico, sem casas decimais, limitado a dez dígitos.

O frontend deverá oferecer combobox ou rádio para sexo e combobox para UF, conforme o enunciado. As opções de UF são: AC, AL, AP, AM, BA, CE, DF, ES, GO, MA, MT, MS, MG, PA, PB, PR, PE, PI, RJ, RN, RS, RO, RR, SC, SP, SE e TO.

A resposta inclui `id`, todos os campos cadastrados e `alergias_detalhes`, com os IDs e nomes das alergias. O campo `numero` é serializado como texto numérico pelo DRF.

### Vacinas

POST `/api/vacinas/`:

```json
{
  "titulo": "Vacina de exemplo",
  "descricao": "Esquema de três doses",
  "doses": 3,
  "periodicidade": 3,
  "intervalo": 2
}
```

`titulo` é obrigatório, com até 60 caracteres. `descricao` é opcional, com até 200. `doses` deve ser um inteiro maior que zero.

| Periodicidade | Unidade |
| --- | --- |
| 1 | Dias |
| 2 | Semanas |
| 3 | Meses |
| 4 | Anos |

Para mais de uma dose, periodicidade válida e intervalo inteiro maior que zero são obrigatórios. Para dose única, periodicidade e intervalo podem ser omitidos ou nulos; não participam do cálculo.

As respostas de vacina incluem também três campos somente leitura, calculados para a data atual em `America/Sao_Paulo`. Valores enviados neles no cadastro são ignorados:

| Campo | Significado |
| --- | --- |
| `estoque_lotes` | Soma das quantidades dos lotes da vacina com validade na data atual ou depois (RN03). |
| `doses_reservadas` | Quantidade de agendas da vacina com situação `Agendado`; cada uma reserva uma dose (RN04). |
| `estoque_disponivel` | `estoque_lotes` menos `doses_reservadas`. Fica em zero quando lotes vencem e as reservas passam do estoque em lotes (RN04). |

### Lotes

POST `/api/lotes/`:

```json
{
  "vacina": 1,
  "numero": "L001",
  "fabricante": "Fabricante A",
  "validade": "2027-03-31",
  "quantidade": 100
}
```

Todos os campos são obrigatórios. A vacina deve existir. `numero` tem até 30 caracteres e é único para cada vacina; o mesmo número pode ser usado em vacinas diferentes. `fabricante` tem até 60 caracteres. `quantidade` é um inteiro maior ou igual a zero, e cada unidade corresponde a uma dose. Datas usam `AAAA-MM-DD`.

A resposta inclui `id`, os campos cadastrados, `vacina_titulo` e `situacao_validade`, calculada para a data atual em `America/Sao_Paulo` (RN20 da [especificação do estoque](estoque-e-regras-agendamento.md)):

| `situacao_validade` | Condição |
| --- | --- |
| `Vencido` | Validade anterior à data atual. |
| `Vence em breve` | Validade entre a data atual e os próximos 30 dias, inclusive. O lote ainda pode ser usado no dia da validade. |
| `Valido` | Validade depois desse prazo. |

A listagem é ordenada por validade e ID e aceita o filtro opcional `/api/lotes/?vacina={id}`. Um filtro inválido retorna 400; uma vacina inexistente retorna lista vazia.

Um lote já registrado em uma aplicação (`agendas.lote_id`) não pode ser excluído: a exclusão retorna 400 com a mensagem em `detail`. Excluir a vacina exclui seus lotes e suas agendas, inclusive quando um lote já foi utilizado. Como não há PUT nem PATCH, um lote cadastrado errado é corrigido por exclusão e novo cadastro, enquanto não tiver sido utilizado.

### Agendamentos

POST `/api/agendas/`:

```json
{
  "usuario": 1,
  "vacina": 1,
  "data": "2026-11-10",
  "hora": "09:30:00",
  "observacoes": "Observação opcional"
}
```

Paciente, vacina, data e hora são obrigatórios. `observacoes` é opcional, com até 200 caracteres. Datas usam `AAAA-MM-DD` e horários usam `HH:MM:SS`.

O POST retorna uma **lista** com todas as agendas criadas, mesmo que a vacina tenha dose única. Exemplo para uma vacina com três doses, periodicidade mensal e intervalo de dois meses:

```json
[
  {
    "id": 1,
    "usuario": 1,
    "usuario_nome": "Maria Silva",
    "vacina": 1,
    "vacina_titulo": "Vacina de exemplo",
    "data": "2026-11-10",
    "hora": "09:30:00",
    "dose": 1,
    "situacao": "Agendado",
    "data_situacao": null,
    "observacoes": "Observação opcional",
    "lote": null,
    "lote_numero": null,
    "lote_validade": null
  },
  {
    "id": 2,
    "usuario": 1,
    "usuario_nome": "Maria Silva",
    "vacina": 1,
    "vacina_titulo": "Vacina de exemplo",
    "data": "2027-01-10",
    "hora": "09:30:00",
    "dose": 2,
    "situacao": "Agendado",
    "data_situacao": null,
    "observacoes": "Observação opcional",
    "lote": null,
    "lote_numero": null,
    "lote_validade": null
  },
  {
    "id": 3,
    "usuario": 1,
    "usuario_nome": "Maria Silva",
    "vacina": 1,
    "vacina_titulo": "Vacina de exemplo",
    "data": "2027-03-10",
    "hora": "09:30:00",
    "dose": 3,
    "situacao": "Agendado",
    "data_situacao": null,
    "observacoes": "Observação opcional",
    "lote": null,
    "lote_numero": null,
    "lote_validade": null
  }
]
```

`dose`, `situacao`, `data_situacao` e `lote` são controlados pelo backend; valores enviados nesses campos na criação são ignorados. `lote`, `lote_numero` e `lote_validade` ficam nulos até a baixa Realizado. Cada agenda começa em `Agendado`, com `data_situacao` nula. Hora e observações são copiadas para todas as doses.

O cálculo usa a data inicial para cada dose. Por exemplo, 31 de janeiro + um mês usa o último dia de fevereiro; + dois meses resulta em 31 de março. As doses são criadas em transação: se uma falhar, nenhuma é mantida.

**Reserva de estoque** ([especificação](estoque-e-regras-agendamento.md), RN04, RN05 e RN07): cada agenda `Agendado` reserva uma dose, sem alterar a quantidade dos lotes. O agendamento só é aceito se o estoque disponível na data da **primeira dose**, ou seja, as doses dos lotes válidos nessa data menos as reservas existentes, cobrir **todas** as doses do esquema (decisões D14 e D24). Caso contrário, nenhuma agenda é criada e a API retorna HTTP 409:

```json
{"detail": "Vacina indisponível: não há doses suficientes da vacina Vacina de exemplo em estoque. O agendamento não foi realizado."}
```

Durante a verificação, os lotes da vacina ficam bloqueados (`select_for_update`) até o fim da transação, para que agendamentos simultâneos não reservem as mesmas doses. Cancelar ou excluir uma agenda `Agendado` libera a sua reserva. Os erros de validação dos campos e das datas das doses continuam retornando 400 e são verificados antes do estoque.

### Filtros e agendas do dia

Exemplos de GET:

```text
/api/agendas/?situacao=Cancelado
/api/agendas/?situacao=Realizado
/api/agendas/?data=2026-11-10
/api/agendas/?usuario=1
/api/agendas/?usuario=1&situacao=Agendado&data=2026-11-10
/api/agendas/hoje/
```

Os filtros podem ser combinados. Valores de situação são sensíveis a maiúsculas: `Agendado`, `Realizado` e `Cancelado`. Datas e filtros inválidos retornam 400.

As listagens gerais e do dia exibem primeiro Agendado, depois Realizado e depois Cancelado; dentro de cada situação, ordenam por data, hora e ID. A rota do dia usa a data atual no fuso `America/Sao_Paulo`.

A consulta por paciente é feita pelo filtro `/api/agendas/?usuario={id}`, com a mesma ordenação da listagem geral. A resposta inclui data, situação, vacina e dose, atendendo ao Item 6. Um paciente sem agendas ou um ID de paciente inexistente retorna uma lista vazia.

### Baixa

POST `/api/agendas/{id}/baixa/`:

```json
{"situacao": "Realizado"}
```

Ou:

```json
{"situacao": "Cancelado"}
```

O backend define `data_situacao` como a data atual em `America/Sao_Paulo`, independentemente da data agendada e de qualquer data enviada pelo cliente. A resposta contém a agenda atualizada. Não há retorno para Agendado por esse endpoint.

Somente agendas com situação `Agendado` recebem baixa. Uma nova baixa em agenda já Realizada ou Cancelada retorna 400, para que a mesma aplicação não desconte o estoque duas vezes (decisão do responsável em 30/11/2026):

```json
{"detail": "Somente agendas com situação Agendado podem receber baixa."}
```

**Consumo do lote** ([especificação](estoque-e-regras-agendamento.md), RN06, D18 e D19): na baixa `Realizado`, o sistema escolhe o lote da vacina válido na data atual, com quantidade maior que zero, que vence primeiro. Ele desconta uma unidade desse lote e o registra na agenda, na mesma transação da baixa. A resposta informa `lote`, `lote_numero` e `lote_validade`. A reserva da agenda vira consumo, então o estoque disponível da vacina não muda. Sem lote válido com quantidade, a baixa é recusada com 400 e a agenda continua `Agendado`:

```json
{"detail": "Não há lote válido da vacina Vacina de exemplo em estoque. A aplicação não foi registrada."}
```

A agenda e os lotes ficam bloqueados (`select_for_update`) até o fim da transação, para que baixas simultâneas não descontem a mesma dose. A baixa `Cancelado` não altera os lotes e libera a reserva. Excluir uma agenda realizada não devolve a unidade ao lote, pois a vacina já foi aplicada (RN07).

<<<<<<< HEAD
### Contas de acesso

POST `/api/contas/login/`:

```json
{"cpf": "52998224725", "senha": "senha-do-administrador"}
```

Somente contas Gestor e Administrador entram por esse endpoint; os pacientes usarão o bot do Telegram. A resposta contém `token`, `nome` e `perfil`. CPF ou senha inválidos retornam 400.

POST `/api/contas/gestores/`, com o cabeçalho `Authorization: Token <token do Administrador>`:

```json
{"cpf": "11144477735", "nome": "Gestor de exemplo", "senha": "senha-do-gestor"}
```

Cria uma conta com perfil Gestor. O CPF precisa ser válido e não pertencer a outra conta, e a senha precisa ter ao menos oito caracteres. A senha nunca é devolvida e é guardada apenas como hash. Sem token, a resposta é 401; com token de uma conta que não é Administrador, 403.

### Endpoints do bot

Usados somente pelo chatbot do Telegram, conforme [contas-e-telegram.md](contas-e-telegram.md). Toda requisição envia dois cabeçalhos:

- `X-Bot-Key`: a mesma chave configurada em `BOT_API_KEY`. Chave ausente ou errada retorna 401.
- `X-Telegram-Chat-Id`: o número do chat. O backend identifica a conta vinculada a esse chat.

Um chat sem conta vinculada só pode usar `cadastro/` e `entrar/`; os demais endpoints retornam 403.

POST `/api/bot/cadastro/` cria a conta Paciente de quem já está cadastrado como paciente:

```json
{"cpf": "52998224725", "data_nascimento": "2000-05-20", "senha": "senha-do-paciente"}
```

O CPF e a data de nascimento precisam corresponder ao mesmo paciente, o CPF não pode ter conta e a senha precisa ter ao menos oito caracteres. A resposta (201) traz `cpf`, `nome` e `perfil`, e o chat fica vinculado à conta.

POST `/api/bot/entrar/` recebe `cpf` e `senha` de qualquer conta e vincula o chat. Cada chat fica vinculado a uma só conta, e cada conta a um só chat: entrar desfaz os vínculos anteriores.

O paciente acessa somente as próprias agendas. O Gestor e o Administrador acessam as de qualquer paciente, informando o CPF dele: em `?cpf=` no GET e no campo `cpf` no POST. Sem CPF, retorna 400; CPF sem paciente, 404.

GET `/api/bot/agendas/` aceita também `?situacao=Agendado`, `Realizado` ou `Cancelado` e usa a mesma ordenação da listagem de agendas.

POST `/api/bot/agendas/` gera as doses como `POST /api/agendas/`, mas recusa data anterior a hoje e, para hoje, horário anterior ao atual (RC12):

```json
{"vacina": 1, "data": "2026-12-10", "hora": "09:00", "observacoes": "", "cpf": "11144477735"}
```

`cpf` é usado apenas por gestores. `observacoes` é opcional. Como no `POST /api/agendas/`, o agendamento reserva uma dose por agenda e é recusado com HTTP 409, sem criar nenhuma agenda, quando o estoque disponível na data da primeira dose não cobre todas as doses (RN05).

GET `/api/bot/vacinas/` usa o mesmo serializer de `/api/vacinas/` e traz `estoque_lotes`, `doses_reservadas` e `estoque_disponivel`, calculados para a data atual. O bot usa `estoque_disponivel` para marcar como indisponíveis as vacinas sem estoque para todas as doses.

POST `/api/bot/agendas/{id}/cancelar/`, sem corpo, exige uma agenda Agendado e cancela, com a data do dia, todas as agendas Agendado do mesmo paciente e da mesma vacina, liberando suas reservas (RN07). As doses Realizado e Cancelado não mudam. A resposta lista as agendas canceladas. O paciente que tentar cancelar a agenda de outro recebe 404.
=======
**Não comparecimento** ([especificação](estoque-e-regras-agendamento.md), RN21 e D25, decisão do responsável em 02/12/2026): uma agenda `Agendado` cujo horário passou há 30 minutos ou mais é marcada como `Cancelado`, com `data_situacao` igual à data do agendamento, e a reserva volta ao estoque disponível. A função `cancelar_agendas_sem_comparecimento`, em `vacinacao/services.py`, é chamada antes das consultas de agendas e vacinas, do agendamento e da baixa. Por isso, a baixa depois da tolerância retorna 400 com a mensagem acima. As demais doses do esquema não são alteradas.
>>>>>>> 5b8d3813f29ae0f240d1b12b97d58f030259c652

## Decisões sobre o modelo

Consulte [as adequações documentadas](modelo-dados.md). A exclusão de um paciente ou de uma vacina apaga suas agendas em cascata, conforme decisão do responsável; a exclusão de uma vacina também apaga seus lotes. A exclusão de alergia remove suas associações, preservando os pacientes. Excluir uma agenda não exclui as outras doses.
