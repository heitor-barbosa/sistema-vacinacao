# Frontend: instalação e uso

## Escopo

Interface React para os itens 1 a 6 do [enunciado](instrucoes-projeto.md). As telas Agendas, Pacientes, Vacinas e Alergias atendem a esses itens. Cada página abre na listagem, com a exclusão. A pedido do responsável pelo projeto, a inclusão e a consulta dos dados completos abrem uma tela própria, separada da listagem, com o botão **‹ Voltar** para retornar; um novo clique na página no menu também volta à listagem.

A página **Início**, com resumo e calendário, e o menu lateral foram solicitados pelo responsável pelo projeto. Não fazem parte do enunciado original nem substituem a funcionalidade adicional do Item 7.

A tela **Estoque** faz parte do controle de estoque por lotes (épico #9, issue #14). Ela gerencia os lotes e mostra, por vacina, as doses em lotes válidos, as reservadas e as disponíveis, calculadas pela API (#12). As telas Vacinas e Novo agendamento também mostram o estoque disponível. A recusa por falta de estoque aparece no Novo agendamento como mensagem da API, com o formulário aberto. O lote usado na aplicação (#13) aparece na confirmação da baixa e na consulta da agenda.

A aplicação não inclui edição, conforme as decisões do projeto. Ao entrar, o **paciente** vê uma única tela, com os próprios agendamentos e as vacinas tomadas (decisão do responsável em 03/12/2026). A **tela de login** dos operadores foi pedida pelo responsável em 02/12/2026 (issue #39): sem sessão, só ela aparece e nenhum dado é carregado. O token devolvido pela API fica no `localStorage` do navegador e vai em todas as requisições. O nome do operador e o botão **Sair** ficam no rodapé do menu lateral. Se a API recusar o token, a sessão é encerrada e a tela de login volta. A tela também tem a verificação **"sou humano"** do Cloudflare Turnstile (componente `VerificacaoHumana`): o botão **Entrar** só é liberado depois dela, e uma tentativa recusada recria o widget, porque cada verificação vale para um único login. Sem conexão com a Cloudflare, a tela avisa que não foi possível carregar a verificação.

## Tecnologias e organização

- React com JavaScript para as telas.
- Vite para desenvolvimento e build.
- CSS próprio e controles HTML para os formulários e tabelas.
- `fetch` para consumir a API Django já existente.
- Estado local do React para o menu e os formulários, sem biblioteca de rotas ou de estado global. A seleção do menu não altera a URL; recarregar a página retorna à tela inicial.

```text
frontend/
├── .env.example
├── Dockerfile             # build e publicação com Nginx (implantação)
├── nginx.conf.template    # Nginx: arquivos do React e encaminhamento de /api
├── index.html
├── package.json
├── package-lock.json
├── vite.config.js
└── src/
    ├── App.jsx
    ├── main.jsx
    ├── api.js
    ├── utils.js
    ├── styles.css
    ├── components/
    │   ├── AnalisePaciente.jsx
    │   ├── Confirmacao.jsx
    │   ├── Detalhes.jsx
    │   └── Mensagens.jsx
    └── pages/
        ├── Login.jsx
        ├── AreaPaciente.jsx
        ├── Inicio.jsx
        ├── Agendas.jsx
        ├── Pacientes.jsx
        ├── Vacinas.jsx
        ├── Estoque.jsx
        └── Alergias.jsx
```

Os componentes cuidam de confirmações, consulta dos dados completos, mensagens e da análise do paciente na tela Agendas. Cada tela possui seu formulário explícito. As regras de geração das doses e mudança de situação permanecem no backend.

## Pré-requisitos

- Node.js 22.12 ou superior e npm. Desenvolvimento verificado com Node.js 24.
- Backend configurado, banco PostgreSQL existente e migrations aplicadas conforme o [manual do backend](backend.md).

## Instalação e configuração

A partir da raiz do repositório:

```bash
cd frontend
npm ci
cp -n .env.example .env
```

O arquivo local `.env` contém o endereço da API e a chave pública do widget "sou humano" do login:

```dotenv
VITE_API_URL=http://127.0.0.1:8000/api
VITE_TURNSTILE_SITE_KEY=1x00000000000000000000AA
```

Os dois valores acima já são o padrão caso o arquivo não exista. A chave é a de teste da Cloudflare, que sempre aprova; na hospedagem, use a Site Key do widget real. Ela é pública e pode ir para o navegador; a chave secreta fica só no backend. Se a API estiver em outro endereço, altere a variável. `VITE_API_URL` é incluída no build do navegador; credenciais do banco pertencem exclusivamente ao `.env` do backend.

No `.env` do backend, `CORS_ALLOWED_ORIGINS` deve permitir a origem usada pelo frontend. Por padrão, `CSRF_TRUSTED_ORIGINS` usa a mesma lista. Use o mesmo nome de host nos dois serviços no desenvolvimento (por exemplo, `127.0.0.1` em ambos) para que o navegador envie os cookies entre as portas. O exemplo fornecido já permite:

```dotenv
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Reinicie o servidor correspondente depois de alterar um `.env`. O `.env` local não é versionado.

## Execução

Use dois terminais.

No primeiro, a partir da raiz, com o banco já configurado:

```bash
cd backend
source .venv/bin/activate
python manage.py runserver
```

No segundo:

```bash
cd frontend
npm run dev
```

Abra `http://127.0.0.1:5173/` e entre com uma conta criada pelo `createsuperuser` ([manual do backend](backend.md#preparação-das-tabelas-e-execução)). A porta é fixa para corresponder à configuração de CORS; se estiver ocupada, o comando informa o erro em vez de escolher outra porta silenciosamente.

## As telas

O menu lateral divide o sistema em Visão geral (Início), Atendimento (Agendas) e Cadastros (Pacientes, Vacinas, Estoque e Alergias). Em telas estreitas, ele passa para o topo da página. A logo SIGV, no topo do menu, leva ao Início na visualização Mês, inclusive quando outra visualização está aberta, a pedido do responsável pelo projeto.

### Início

- É a tela inicial e mostra o total de agendas de hoje, aguardando aplicação, realizadas e canceladas.
- O calendário segue a organização do Google Agenda, a pedido do responsável pelo projeto. Uma barra no topo traz, à esquerda, o título do período exibido seguido de **‹** e **›**, com o total de agendamentos nesse período logo abaixo; à direita, **Hoje** ao lado do seletor **Visualização**, com as opções **Dia**, **Semana**, **Mês** e **Ano**. A tela sempre abre em **Mês**, no mês atual. Como no Google Agenda, **Hoje** e o seletor têm formato de pílula, e as setas são ícones redondos sem borda. A pedido do responsável pelo projeto, o formato de pílula do **Hoje** foi adotado em todos os botões do sistema (como **Novo paciente**, **Nova vacina**, **Novo lote**, **Nova alergia** e as ações das tabelas), mantendo as cores de cada tipo; o menu lateral, os dias do calendário e os cards de vacina mantêm a forma própria.
- **‹** e **›** avançam ou voltam um dia, uma semana, um mês ou um ano, conforme a visualização. **Hoje** volta à data atual, mantendo a visualização. O dia atual fica destacado, considerando `America/Sao_Paulo`, e os dias anteriores a hoje aparecem acinzentados, mas continuam clicáveis para consulta.
- Em **Mês**, **Semana** e **Ano**, clicar em um dia abre a visualização **Dia** desse dia.
- **Mês:** apresenta uma prévia dos agendamentos de cada dia: horário e paciente de até três agendas, com a cor da situação, e a quantidade restante. O cabeçalho de cada dia mostra o número do dia e um contador com o total de agendamentos. A grade se adapta ao tamanho da janela:
  - **Altura:** as semanas do mês (5 ou 6) dividem o espaço livre abaixo do resumo, para que o mês inteiro apareça sem rolagem. Cada semana fica entre 2,8rem e 6,6rem. Em janelas muito baixas, a página volta a rolar.
  - **Eventos que não cabem:** ficam ocultos inteiros, nunca cortados ao meio nem ao lado do número. Quando não cabe nenhum, o dia mostra só o número e o contador, que continua informando o total.
  - **Dias estreitos** (até 8rem de largura): cada evento mostra só o horário, com a cor da situação, sem o nome do paciente. A regra usa *container queries* do CSS, ou seja, cada dia se adapta à própria largura.
- **Semana:** mostra os sete dias, de domingo a sábado, em colunas, e as horas em linhas, das 7h às 18h, incluindo outras horas quando há agendas fora desse período. Cada agenda aparece na sua hora e no seu dia, com horário e paciente na cor da situação (só o horário se a coluna for estreita). No dia atual, a hora corrente fica destacada.
- **Ano:** mostra os doze meses em calendários compactos, com um ponto nos dias que têm agendamentos.
- **Dia:** um minicalendário compacto do mês fica à esquerda, com o dia selecionado destacado e setas **‹ ›** que trocam só o mês exibido nele, sem mudar o dia aberto, e a visão do dia por horário à direita. Ela mostra as faixas das 7h às 18h e inclui outras horas quando há agendas fora desse período. No dia atual, a hora corrente fica destacada.
- Na visão **Dia**, cada agenda aparece na faixa da sua hora, com horário, paciente, vacina, dose, situação e observações. A data da situação aparece em uma tag, a pedido do responsável pelo projeto: **Realizado em** em verde ou **Cancelado em** em vermelho; nas aplicadas, o lote e a sua validade aparecem em duas tags próprias (**Lote** e **Validade**). As agendas com situação Agendado têm os botões **Realizar** e **Cancelar agenda**, que dão baixa após uma confirmação. Ao realizar, a mensagem informa o lote escolhido pelo sistema. **Gerenciar este dia** abre a tela Agendas filtrada pela data, onde também fica a exclusão.
- Os dados vêm de `GET /api/agendas/`; o backend não foi alterado.

### Agendas

- Ao ser aberta pelo menu, exibe as agendas de hoje, considerando `America/Sao_Paulo`.
- Filtros por data, situação e paciente são aplicados automaticamente quando alterados.
- **Hoje** aplica a data atual, preservando os outros filtros. **Limpar filtros** mostra todas as datas, pacientes e situações.
- A listagem mantém a ordem devolvida pelo backend: Agendado, Realizado e Cancelado, seguida de data e horário dentro de cada situação.
- **Novo agendamento** abre uma tela própria, que solicita paciente, vacina, data da primeira dose, horário e observações opcionais. É necessário ter pelo menos um paciente e uma vacina cadastrados.
- A quantidade de doses, o intervalo e o estoque disponível hoje da vacina são apresentados no formulário. Se o estoque não cobrir todas as doses do esquema, um aviso informa que o agendamento pode ser recusado. A decisão é do backend, que confere o estoque na data da primeira dose; o frontend não recalcula o esquema vacinal nem o estoque.
- Se a vacina estiver indisponível, a mensagem da API é exibida e o formulário continua aberto com os valores preenchidos.
- Depois da inclusão, a lista passa a mostrar todas as datas do paciente escolhido, permitindo conferir as doses geradas.
- **Consultar** mostra os dados completos, inclusive observações, data da situação e, nas agendas realizadas, o lote aplicado com sua validade.
- Agendas com situação Agendado oferecem **Realizar** e **Cancelar agenda**, com confirmação. A data da situação e o lote são definidos pelo backend. Ao realizar, a mensagem informa o lote usado: *"Aplicação registrada com o lote {número}, validade {data}."* Se não houver lote válido, a mensagem de recusa da API é exibida e a agenda continua Agendado.
- **Excluir** remove somente a agenda selecionada, preservando as outras doses.
- **Análise do paciente:** quando a lista está filtrada apenas por um paciente, como ao clicar em **Ver agendamentos** na tela Pacientes, um card horizontal acima da tabela resume os agendamentos dele em dois gráficos lado a lado, a pedido do responsável pelo projeto. Com outro filtro (data ou situação), a lista fica parcial e o card não aparece.
  - **Situação dos agendamentos:** anel dividido em realizadas, agendadas e canceladas, com a taxa de cancelamento no centro e a legenda com quantidades e porcentagens.
  - **Doses aplicadas por vacina:** gráfico de ondas com uma linha suave para cada vacina já tomada. O eixo horizontal mostra os meses, do mês anterior à primeira dose aplicada até o mês atual, e o vertical, o total de doses aplicadas acumuladas, contadas pela data da situação das agendas Realizado. Ao passar o cursor sobre uma linha, ela fica em destaque, o fundo do gráfico (grade e demais linhas) fica desfocado e esmaecido, com os rótulos dos eixos nítidos, e um tooltip mostra a vacina, a dose e a data da aplicação mais próxima do cursor, com o total aplicado até ali. Quando várias vacinas tiveram dose no mesmo mês e chegaram ao mesmo total, as linhas ficam sobrepostas no mesmo ponto; nesse caso, enquanto o cursor está no ponto, essas linhas se afastam na vertical, em leque e na ordem da legenda, para que cada cor fique visível, e voltam ao lugar quando o cursor sai. O tooltip lista todas elas na mesma ordem, cada uma com a data da sua aplicação. Cada mês com dose aplicada tem um ponto, que também pode receber foco pelo teclado (Tab) e mostra o mesmo tooltip. A legenda informa a cor e o total de cada vacina. As cores são fixas e não se repetem, por isso o gráfico mostra até 8 vacinas e avisa quando houver outras.
  - **Animação de abertura:** ao abrir a análise, o anel se preenche em giro, as linhas das ondas se desenham da esquerda para a direita, uma após a outra, com os pontos surgindo quando a linha chega a eles, os eixos aparecem gradualmente e os números (porcentagem do anel e valores das legendas) sobem de 0 até o valor final. Com a opção "reduzir movimento" ativada no sistema operacional, tudo aparece pronto. As animações usam CSS (`@property`, máscara e `stroke-dashoffset`); só a contagem dos números usa `requestAnimationFrame`.
  - Os cálculos são feitos no frontend, a partir da lista já carregada, e os gráficos usam apenas CSS e SVG; o backend não foi alterado.

### Pacientes

- Cadastro com todos os campos exigidos, sexo e UF em seletores e alergias em caixas de seleção opcionais.
- O CPF é obrigatório no cadastro e pode ser digitado com ou sem pontuação; a tela envia somente os 11 dígitos, e o backend confere os dígitos verificadores e a duplicidade. A listagem e a consulta mostram o CPF formatado, ou "—" para os pacientes cadastrados antes desse campo. O CPF identifica o paciente no bot do Telegram ([contas-e-telegram.md](contas-e-telegram.md)).
- A consulta apresenta todos os dados cadastrados e os nomes das alergias.
- **Ver agendamentos** abre a tela Agendas com o filtro `usuario`, sem restringir a data.
- A exclusão pede confirmação e informa que todas as agendas do paciente também serão removidas.

### Vacinas

- **Nova vacina** abre uma tela própria de cadastro de título, descrição opcional e quantidade de doses.
- Para mais de uma dose, periodicidade e intervalo são exibidos e obrigatórios.
- Para dose única, periodicidade e intervalo são enviados como nulos.
- A listagem mostra o estoque disponível de cada vacina, calculado pela API.
- **Consultar** abre uma tela própria com os dados completos, inclusive o estoque disponível. A exclusão avisa da cascata das agendas.

### Estoque

- Cada vacina aparece em um card com as doses disponíveis em destaque. Abaixo, a pedido do responsável pelo projeto, cada número fica em uma tag própria, com o nome por extenso e uma explicação ao passar o mouse: doses em lotes válidos (verde), doses reservadas (azul) e quantidade de lotes (cinza). Os avisos ficam em uma segunda linha de tags: lotes que vencem em breve (amarelo), lotes vencidos e reservas acima do estoque (vermelho). Os valores de estoque vêm da API (`estoque_lotes`, `doses_reservadas` e `estoque_disponivel`), calculados para a data atual (RN03, RN04).
- Quando as reservas passam das doses em lotes válidos, o que acontece se lotes vencerem depois dos agendamentos, o card mostra **Reservas acima do estoque** e a tela da vacina explica que as aplicações sem lote válido serão recusadas na baixa.
- Ao clicar no card, abre-se uma tela própria da vacina, separada dos cards, com o resumo do estoque e todos os dados de cada lote: número, fabricante, validade, classificação e quantidade de doses. Os lotes seguem a ordem de validade devolvida pela API, e a classificação é calculada pelo backend: **Válido**, **Vence em breve** (até 30 dias) ou **Vencido** (RN20).
- **Novo lote** também abre uma tela própria, que solicita vacina, número do lote, fabricante, validade e quantidade de doses. Aberta a partir de uma vacina, ela já vem com essa vacina escolhida. É necessário ter pelo menos uma vacina cadastrada. Depois do cadastro, abre-se a tela da vacina do lote; **Cancelar** volta à tela anterior.
- **‹ Voltar ao estoque** ou um novo clique em Estoque no menu retornam aos cards.
- Os dados vêm de `GET /api/lotes/` e `GET /api/vacinas/`, agrupados por vacina na tela.
- A exclusão de um lote, na tela da vacina, pede confirmação. Um lote já utilizado em uma aplicação não pode ser excluído; nesse caso, a mensagem da API é exibida e o lote permanece na lista.
- Como a API não oferece edição, um lote cadastrado errado é corrigido por exclusão e novo cadastro, enquanto não tiver sido utilizado.

### Alergias

- **Nova alergia** abre uma tela própria de cadastro simples pelo nome.
- A listagem apresenta ID e nome, ou seja, todos os dados do cadastro.
- A exclusão informa que a alergia será removida dos pacientes associados; os pacientes são preservados.

## Validações e respostas

Os formulários usam campos obrigatórios, limites de tamanho e tipos adequados, além das validações da API. Em caso de falha de inclusão, a tela de cadastro permanece aberta com os valores preenchidos; em caso de sucesso, volta para a listagem (no Estoque, para a tela da vacina do lote). Falhas de exclusão ou baixa fecham a confirmação e mostram a mensagem de erro na tela.

Há estados de carregamento, lista vazia, sucesso e erro. Os botões de envio ficam desabilitados durante a operação. As requisições de consulta são canceladas quando a tela ou os filtros mudam, para evitar respostas antigas sobrepondo os novos filtros.

Datas são enviadas como `AAAA-MM-DD` e apresentadas nas tabelas como `DD/MM/AAAA`. Horários são enviados sem conversão de fuso. O POST de agendamento é tratado como uma lista de agendas, inclusive quando houver dose única.

## Verificação e build

Em `frontend/`:

```bash
npm test
npm run build
```

Os 27 testes de frontend usam Vitest e React Testing Library com respostas controladas da API. Eles verificam os cadastros, o CPF do paciente, as telas próprias de cadastro e consulta, os cards de vacina com as doses por lote, o estoque disponível e as reservas acima do estoque, a classificação da validade, a recusa ao excluir lote utilizado, zero ou várias alergias, consulta por paciente e sua análise, criação das doses, estoque no agendamento e recusa por indisponibilidade, baixa com o lote aplicado, filtros, confirmações, exclusão, calendário nas visualizações Dia, Semana, Mês e Ano (inclusive dias passados e retorno pela logo), falhas de conexão e mensagens de validação. Não precisam de banco ou backend em execução e não substituem os testes das regras de negócio do Django.

O build gera os arquivos em `frontend/dist/`, ignorados pelo Git. Para inspecionar o build localmente:

```bash
npm run preview
```

O preview usa `http://127.0.0.1:4173/`. Para consumir a API nessa origem, acrescente `http://127.0.0.1:4173` a `CORS_ALLOWED_ORIGINS` do backend e a `CSRF_TRUSTED_ORIGINS`, se esta estiver definida, e reinicie-o. O preview serve os arquivos compilados; a API Django continua sendo executada separadamente. O endereço da API usado pelo build é definido durante `npm run build`.

## Implantação

Na implantação, o build é gerado dentro da imagem Docker definida em `frontend/Dockerfile` e servido pelo Nginx. Nessa imagem, `VITE_API_URL` vale `/api`: o navegador chama a API no mesmo endereço do frontend, e o Nginx encaminha essas requisições ao backend indicado por `API_UPSTREAM`. Assim, não é preciso configurar CORS. Os detalhes estão no [guia de implantação](implantacao.md).
