import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App.jsx';
import { requisicao } from './api.js';
import { dataHoje, diasDoCalendario, formatarData } from './utils.js';

// O operador já está logado; a tela de login é testada em Login.test.jsx.
vi.mock('./api.js', () => ({
  requisicao: vi.fn(),
  lerSessao: async () => ({ usuario: 'operador', perfil: 'Gestor' }),
  sair: vi.fn(),
}));

let alergias;
let pacientes;
let vacinas;
let agendas;
let lotes;

// Campos de estoque como a API devolve: lotes não vencidos menos as agendas Agendado (RN03, RN04).
function comEstoque(vacina) {
  const lotesValidos = lotes.filter((lote) => lote.vacina === vacina.id && lote.situacao_validade !== 'Vencido');
  const estoqueLotes = lotesValidos.reduce((total, lote) => total + lote.quantidade, 0);
  const reservadas = agendas.filter((agenda) => agenda.vacina === vacina.id && agenda.situacao === 'Agendado').length;
  return {
    ...vacina, estoque_lotes: estoqueLotes, doses_reservadas: reservadas,
    estoque_disponivel: Math.max(estoqueLotes - reservadas, 0),
  };
}

// Respostas controladas do contrato da API. O cálculo das doses e a escolha do lote são testados no backend.
async function apiSimulada(caminho, { method = 'GET', dados } = {}) {
  const url = new URL(caminho, 'http://api.test');
  const partes = url.pathname.split('/').filter(Boolean);
  const recurso = partes[0];
  const id = Number(partes[1]);
  const listas = { alergias, usuarios: pacientes, vacinas, agendas, lotes };

  if (method === 'GET') {
    let lista = listas[recurso];
    if (recurso === 'agendas') {
      for (const campo of ['data', 'situacao', 'usuario']) {
        if (url.searchParams.get(campo)) lista = lista.filter((item) => String(item[campo]) === url.searchParams.get(campo));
      }
    }
    if (recurso === 'vacinas') lista = lista.map(comEstoque);
    return structuredClone(lista);
  }
  if (method === 'DELETE') {
    const lista = listas[recurso];
    lista.splice(lista.findIndex((item) => item.id === id), 1);
    return null;
  }
  if (recurso === 'agendas' && partes[2] === 'baixa') {
    const agenda = agendas.find((item) => item.id === id);
    Object.assign(agenda, dados, { data_situacao: dataHoje() });
    if (dados.situacao === 'Realizado') Object.assign(agenda, { lote: 7, lote_numero: 'L007', lote_validade: '2027-03-31' });
    return structuredClone(agenda);
  }
  if (recurso === 'agendas') {
    const criadas = ['2028-01-31', '2028-02-29', '2028-03-31'].map((data, indice) => ({
      ...dados, data, id: indice + 1, dose: indice + 1, situacao: 'Agendado',
      data_situacao: null, usuario_nome: 'Maria', vacina_titulo: 'Vacina mensal', hora: '09:30:00',
    }));
    agendas.push(...criadas);
    return structuredClone(criadas);
  }
  const registro = { ...dados, id: listas[recurso].length + 1 };
  if (recurso === 'usuarios') registro.alergias_detalhes = alergias.filter((item) => dados.alergias.includes(item.id));
  if (recurso === 'lotes') {
    registro.vacina_titulo = vacinas.find((item) => item.id === dados.vacina).titulo;
    registro.situacao_validade = 'Valido';
  }
  listas[recurso].push(registro);
  return structuredClone(registro);
}

beforeEach(() => {
  alergias = [{ id: 1, nome: 'Ovo' }, { id: 2, nome: 'Látex' }];
  pacientes = [{
    id: 1, nome: 'Maria', cpf: '52998224725', data_nascimento: '2000-05-20', sexo: 'F',
    logradouro: 'Rua A', numero: '10', setor: 'Centro', cidade: 'Goiânia', uf: 'GO',
    alergias: [], alergias_detalhes: [],
  }];
  vacinas = [{ id: 1, titulo: 'Vacina mensal', descricao: 'Descrição completa', doses: 3, periodicidade: 3, intervalo: 1 }];
  agendas = [];
  lotes = [];
  requisicao.mockReset();
  requisicao.mockImplementation(apiSimulada);
});

async function renderizarPlataforma() {
  render(<App />);
  await screen.findByRole('navigation');
}

async function abrirPagina(user, nome) {
  await user.click(within(screen.getByRole('navigation')).getByRole('button', { name: nome, exact: true }));
  await screen.findByRole('table');
}

async function abrirEstoque(user) {
  await user.click(within(screen.getByRole('navigation')).getByRole('button', { name: 'Estoque', exact: true }));
  await screen.findByRole('region', { name: 'Vacinas em estoque' });
}

async function preencherPaciente(user, nome, cpf = '111.444.777-35') {
  await user.click(screen.getByRole('button', { name: 'Novo paciente', exact: true }));
  const formulario = within(screen.getByRole('region', { name: 'Cadastro de paciente' }));
  await user.type(formulario.getByRole('textbox', { name: 'Nome', exact: true }), nome);
  await user.type(formulario.getByRole('textbox', { name: 'CPF' }), cpf);
  await user.type(formulario.getByLabelText('Data de nascimento'), '2000-01-01');
  await user.selectOptions(formulario.getByRole('combobox', { name: 'Sexo' }), 'F');
  await user.type(formulario.getByLabelText('Logradouro'), 'Rua de teste');
  await user.type(formulario.getByLabelText('Número'), '20');
  await user.type(formulario.getByLabelText('Setor'), 'Centro');
  await user.type(formulario.getByLabelText('Cidade'), 'Goiânia');
  await user.selectOptions(formulario.getByRole('combobox', { name: 'UF' }), 'GO');
  return formulario;
}

describe('telas essenciais', () => {
  it('cadastra alergia e exige confirmação antes de excluir', async () => {
    const user = userEvent.setup();
    await renderizarPlataforma();
    await abrirPagina(user, 'Alergias');
    await user.click(screen.getByRole('button', { name: 'Nova alergia' }));
    await user.type(screen.getByRole('textbox', { name: 'Nome' }), 'Poeira');
    await user.click(screen.getByRole('button', { name: 'Salvar alergia' }));
    const linha = await screen.findByRole('row', { name: /Poeira/ });
    expect(requisicao).toHaveBeenCalledWith('/alergias/', { method: 'POST', dados: { nome: 'Poeira' } });
    await user.click(within(linha).getByRole('button', { name: 'Excluir' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Voltar' }));
    expect(requisicao.mock.calls.some(([, opcoes]) => opcoes?.method === 'DELETE')).toBe(false);
    await user.click(within(linha).getByRole('button', { name: 'Excluir' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar' }));
    await waitFor(() => expect(screen.queryByText('Poeira', { exact: true })).toBeNull());
  });

  it('cadastra vacina de dose única e vacina com intervalo obrigatório', async () => {
    const user = userEvent.setup();
    await renderizarPlataforma();
    await abrirPagina(user, 'Vacinas');
    await user.click(screen.getByRole('button', { name: 'Nova vacina', exact: true }));
    await user.type(screen.getByLabelText('Título'), 'Dose única');
    expect(screen.queryByRole('combobox', { name: 'Periodicidade' })).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Salvar vacina' }));
    await screen.findByRole('row', { name: /Dose única/ });
    expect(requisicao).toHaveBeenCalledWith('/vacinas/', { method: 'POST', dados: {
      titulo: 'Dose única', descricao: '', doses: 1, periodicidade: null, intervalo: null,
    } });
    await user.click(screen.getByRole('button', { name: 'Nova vacina', exact: true }));
    await user.type(screen.getByLabelText('Título'), 'Duas doses');
    await user.clear(screen.getByLabelText('Doses'));
    await user.type(screen.getByLabelText('Doses'), '2');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Periodicidade' }), '2');
    await user.type(screen.getByLabelText('Intervalo'), '3');
    await user.click(screen.getByRole('button', { name: 'Salvar vacina' }));
    await screen.findByRole('row', { name: /Duas doses/ });
    expect(requisicao).toHaveBeenCalledWith('/vacinas/', { method: 'POST', dados: {
      titulo: 'Duas doses', descricao: '', doses: 2, periodicidade: 2, intervalo: 3,
    } });
  });

  it('mostra cada vacina em um card e abre uma tela com as doses de cada lote', async () => {
    const user = userEvent.setup();
    vacinas.push({ id: 2, titulo: 'Vacina anual', descricao: '', doses: 1, periodicidade: null, intervalo: null });
    lotes = [
      { id: 1, vacina: 2, vacina_titulo: 'Vacina anual', numero: 'A01', fabricante: 'Fabricante B', validade: '2026-01-10', quantidade: 5, situacao_validade: 'Vencido' },
      { id: 2, vacina: 2, vacina_titulo: 'Vacina anual', numero: 'A02', fabricante: 'Fabricante B', validade: '2026-12-20', quantidade: 30, situacao_validade: 'Vence em breve' },
    ];
    await renderizarPlataforma();
    await abrirEstoque(user);
    const anual = screen.getByRole('button', { name: /^Vacina anual/ });
    expect(anual.textContent).toContain('30doses disponíveis');
    expect(anual.textContent).toContain('30 doses em lotes válidos');
    expect(anual.textContent).toContain('0 doses reservadas');
    expect(anual.textContent).toContain('2 lotes');
    expect(anual.textContent).not.toContain('Reservas acima do estoque');
    expect(anual.textContent).toContain('1 lote vence em breve');
    expect(anual.textContent).toContain('1 lote vencido');
    expect(screen.getByRole('button', { name: /^Vacina mensal/ }).textContent).toContain('Nenhum lote cadastrado');

    await user.click(anual);
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Vacina anual');
    expect(screen.queryByRole('region', { name: 'Vacinas em estoque' })).toBeNull();
    const itens = within(screen.getByRole('region', { name: 'Lotes de Vacina anual' })).getAllByRole('listitem');
    expect(itens[0].textContent).toContain('Lote A01');
    expect(itens[0].textContent).toContain('10/01/2026');
    expect(itens[0].textContent).toContain('5 doses');
    expect(itens[1].textContent).toContain('Vence em breve');
    expect(itens[1].textContent).toContain('30 doses');

    await user.click(screen.getByRole('button', { name: '‹ Voltar ao estoque' }));
    expect(screen.getByRole('region', { name: 'Vacinas em estoque' })).toBeTruthy();
    await user.click(screen.getByRole('button', { name: /^Vacina anual/ }));
    await abrirEstoque(user);
    expect(screen.queryByRole('region', { name: 'Lotes de Vacina anual' })).toBeNull();
  });

  it('cadastra lote em uma tela própria e volta para a vacina do lote', async () => {
    const user = userEvent.setup();
    await renderizarPlataforma();
    await abrirEstoque(user);
    await user.click(screen.getByRole('button', { name: 'Novo lote' }));
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Novo lote');
    expect(screen.queryByRole('region', { name: 'Vacinas em estoque' })).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect(screen.getByRole('region', { name: 'Vacinas em estoque' })).toBeTruthy();

    await user.click(screen.getByRole('button', { name: /^Vacina mensal/ }));
    await user.click(screen.getByRole('button', { name: 'Novo lote' }));
    const formulario = within(screen.getByRole('region', { name: 'Cadastro de lote' }));
    expect(formulario.getByRole('combobox', { name: 'Vacina' }).value).toBe('1');
    await user.type(formulario.getByLabelText('Número do lote'), 'L001');
    await user.type(formulario.getByLabelText('Fabricante'), 'Fabricante A');
    await user.type(formulario.getByLabelText('Validade'), '2027-03-31');
    await user.type(formulario.getByLabelText('Quantidade de doses'), '100');
    await user.click(formulario.getByRole('button', { name: 'Salvar lote' }));
    await screen.findByText('Lote cadastrado.');
    expect(requisicao).toHaveBeenCalledWith('/lotes/', { method: 'POST', dados: {
      vacina: 1, numero: 'L001', fabricante: 'Fabricante A', validade: '2027-03-31', quantidade: 100,
    } });
    const painel = await screen.findByRole('region', { name: 'Lotes de Vacina mensal' });
    expect(painel.textContent).toContain('Lote L001');
    expect(painel.textContent).toContain('31/03/2027');
    expect(painel.textContent).toContain('100 doses');
    expect(screen.getByText(/doses disponíveis/).textContent).toBe('100 doses disponíveis · 100 em lotes válidos · 0 reservada(s) · 1 lote(s)');
  });

  it('mostra as reservas e destaca quando elas passam do estoque em lotes', async () => {
    const user = userEvent.setup();
    lotes = [{
      id: 1, vacina: 1, vacina_titulo: 'Vacina mensal', numero: 'L001', fabricante: 'Fabricante A',
      validade: '2027-03-31', quantidade: 1, situacao_validade: 'Valido',
    }];
    const base = { usuario: 1, usuario_nome: 'Maria', vacina: 1, vacina_titulo: 'Vacina mensal', hora: '09:30:00', situacao: 'Agendado', data_situacao: null };
    agendas = [{ ...base, id: 1, data: '2027-01-10', dose: 1 }, { ...base, id: 2, data: '2027-02-10', dose: 2 }];
    await renderizarPlataforma();
    await abrirEstoque(user);
    const cartao = screen.getByRole('button', { name: /^Vacina mensal/ });
    expect(cartao.textContent).toContain('0doses disponíveis');
    expect(cartao.textContent).toContain('1 dose em lotes válidos');
    expect(cartao.textContent).toContain('2 doses reservadas');
    expect(cartao.textContent).toContain('Reservas acima do estoque');
    await user.click(cartao);
    expect(screen.getByText(/há mais doses reservadas do que doses em lotes válidos/)).toBeTruthy();

    await abrirPagina(user, 'Vacinas');
    const linha = screen.getByRole('row', { name: /Vacina mensal/ });
    expect(within(linha).getAllByRole('cell')[4].textContent).toBe('0');
  });

  it('mantém o lote e mostra a mensagem da API quando ele já foi utilizado', async () => {
    const user = userEvent.setup();
    lotes = [{
      id: 1, vacina: 1, vacina_titulo: 'Vacina mensal', numero: 'L001', fabricante: 'Fabricante A',
      validade: '2027-03-31', quantidade: 99, situacao_validade: 'Valido',
    }];
    requisicao.mockImplementation((caminho, opcoes = {}) => {
      if (opcoes.method === 'DELETE') {
        return Promise.reject(new Error('O lote já foi utilizado em uma aplicação e não pode ser excluído.'));
      }
      return apiSimulada(caminho, opcoes);
    });
    await renderizarPlataforma();
    await abrirEstoque(user);
    await user.click(screen.getByRole('button', { name: /^Vacina mensal/ }));
    await user.click(screen.getByRole('button', { name: 'Excluir' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar' }));
    expect((await screen.findByRole('alert')).textContent).toContain('O lote já foi utilizado em uma aplicação');
    expect(requisicao).toHaveBeenCalledWith('/lotes/1/', { method: 'DELETE' });
    expect(screen.getByRole('region', { name: 'Lotes de Vacina mensal' }).textContent).toContain('Lote L001');
  });

  it('cadastra pacientes com zero ou várias alergias e consulta seus dados', async () => {
    const user = userEvent.setup();
    await renderizarPlataforma();
    await abrirPagina(user, 'Pacientes');
    let formulario = await preencherPaciente(user, 'Sem alergias');
    await user.click(formulario.getByRole('button', { name: 'Salvar paciente' }));
    await screen.findByRole('row', { name: /Sem alergias/ });
    expect(pacientes[1].alergias).toEqual([]);
    expect(pacientes[1].cpf).toBe('11144477735');
    formulario = await preencherPaciente(user, 'Com alergias', '39053344705');
    await user.click(formulario.getByRole('checkbox', { name: 'Ovo' }));
    await user.click(formulario.getByRole('checkbox', { name: 'Látex' }));
    await user.click(formulario.getByRole('button', { name: 'Salvar paciente' }));
    const linha = await screen.findByRole('row', { name: /Com alergias/ });
    expect(pacientes[2].alergias).toEqual([1, 2]);
    expect(pacientes[2].sexo).toBe('F');
    expect(pacientes[2].uf).toBe('GO');
    expect(screen.getByRole('row', { name: /Maria/ }).textContent).toContain('529.982.247-25');
    await user.click(within(linha).getByRole('button', { name: 'Consultar' }));
    const detalhes = screen.getByRole('region', { name: 'Dados do paciente' });
    expect(detalhes.textContent).toContain('Ovo, Látex');
    expect(detalhes.textContent).toContain('Rua de teste');
    expect(detalhes.textContent).toContain('390.533.447-05');
  });

  it('abre as agendas do paciente sem restringir ao dia corrente', async () => {
    const user = userEvent.setup();
    await renderizarPlataforma();
    await abrirPagina(user, 'Pacientes');
    await user.click(screen.getByRole('button', { name: 'Ver agendamentos' }));
    await screen.findByRole('table');
    expect(requisicao).toHaveBeenCalledWith('/agendas/?usuario=1', expect.any(Object));
    const filtros = within(screen.getByRole('region', { name: 'Filtros de agendas' }));
    expect(filtros.getByLabelText('Data').value).toBe('');
    expect(filtros.getByRole('combobox', { name: 'Paciente' }).value).toBe('1');
  });

  it('lista no tooltip todas as vacinas cujas linhas passam pelo mesmo ponto', async () => {
    const user = userEvent.setup();
    const base = { usuario: 1, usuario_nome: 'Maria', hora: '09:00:00', observacoes: '', dose: 1, situacao: 'Realizado' };
    agendas = [
      { ...base, id: 1, vacina: 1, vacina_titulo: 'Vacina mensal', data: '2020-03-05', data_situacao: '2020-03-05' },
      { ...base, id: 2, vacina: 2, vacina_titulo: 'Vacina anual', data: '2020-03-20', data_situacao: '2020-03-20' },
      { ...base, id: 3, vacina: 3, vacina_titulo: 'Vacina de reforço', data: '2020-05-02', data_situacao: '2020-05-02' },
    ];
    await renderizarPlataforma();
    await abrirPagina(user, 'Pacientes');
    await user.click(screen.getByRole('button', { name: 'Ver agendamentos' }));
    const ondas = await screen.findByRole('region', { name: 'Doses aplicadas por vacina' });

    // As duas primeiras vacinas sobem no mesmo mês até o mesmo total: as linhas ficam sobrepostas.
    await user.hover(within(ondas).getByLabelText('Vacina anual: Dose 1 aplicada em 20/03/2020'));
    const tooltip = screen.getByRole('tooltip');
    expect(tooltip.textContent).toContain('Vacina anualDose 1 aplicada em 20/03/2020');
    expect(tooltip.textContent).toContain('Vacina mensalDose 1 aplicada em 05/03/2020');
    expect(tooltip.textContent).not.toContain('Vacina de reforço');
    expect(tooltip.textContent).toContain('Total aplicado em cada vacina: 1 dose(s)');
    // As linhas do ponto continuam acesas e se afastam em leque, na ordem da legenda; a outra fica apagada e no lugar.
    const series = [...ondas.querySelectorAll('.ondas-serie')];
    expect(ondas.querySelectorAll('.ondas-serie.apagada')).toHaveLength(1);
    expect(series.map((serie) => serie.style.transform)).toEqual(['translateY(-5px)', 'translateY(5px)', 'translateY(0px)']);
    // O fundo do gráfico (grade e linhas apagadas) fica desfocado pelo CSS enquanto há destaque.
    expect(ondas.querySelector('svg').getAttribute('class')).toBe('ondas com-destaque');

    // Ao tirar o cursor, as linhas voltam à posição original.
    await user.unhover(ondas.querySelector('svg'));
    expect(screen.queryByRole('tooltip')).toBeNull();
    expect(series.map((serie) => serie.style.transform)).toEqual(['translateY(0px)', 'translateY(0px)', 'translateY(0px)']);
    expect(ondas.querySelector('svg').getAttribute('class')).toBe('ondas');
  });

  it('mostra a análise do paciente com situação, pontualidade e progresso por vacina', async () => {
    const user = userEvent.setup();
    const base = { usuario: 1, usuario_nome: 'Maria', hora: '09:00:00', observacoes: '' };
    const mensal = { ...base, vacina: 1, vacina_titulo: 'Vacina mensal' };
    const anual = { ...base, vacina: 2, vacina_titulo: 'Vacina anual' };
    agendas = [
      { ...mensal, id: 1, dose: 1, data: '2020-01-10', situacao: 'Realizado', data_situacao: '2020-01-10' },
      { ...mensal, id: 2, dose: 2, data: '2020-02-10', situacao: 'Realizado', data_situacao: '2020-02-15' },
      { ...mensal, id: 3, dose: 3, data: '2020-03-10', situacao: 'Agendado', data_situacao: null },
      { ...anual, id: 4, dose: 1, data: '2020-01-20', situacao: 'Cancelado', data_situacao: '2020-01-18' },
      { ...anual, id: 5, dose: 2, data: '2099-01-20', situacao: 'Agendado', data_situacao: null },
    ];
    await renderizarPlataforma();
    await abrirPagina(user, 'Pacientes');
    await user.click(screen.getByRole('button', { name: 'Ver agendamentos' }));
    const analise = await screen.findByRole('region', { name: 'Análise do paciente' });

    const situacao = within(analise).getByRole('region', { name: 'Situação dos agendamentos' });
    expect(within(situacao).getByRole('img', { name: 'Taxa de cancelamento: 20%' })).toBeTruthy();
    expect(situacao.textContent).toContain('Realizadas: 2 (40%)');
    expect(situacao.textContent).toContain('Agendadas: 2 (40%)');

    // Ondas: uma linha por vacina tomada, com as doses aplicadas acumuladas; a vacina sem dose aplicada fica de fora.
    const ondas = within(analise).getByRole('region', { name: 'Doses aplicadas por vacina' });
    expect(within(ondas).getByRole('group', { name: 'Vacina mensal: 2 dose(s) aplicada(s)' })).toBeTruthy();
    expect(ondas.querySelectorAll('.ondas-linha')).toHaveLength(1);
    const pontos = [...ondas.querySelectorAll('.ondas-ponto')];
    expect(pontos.map((ponto) => ponto.getAttribute('aria-label'))).toEqual([
      'Vacina mensal: Dose 1 aplicada em 10/01/2020', 'Vacina mensal: Dose 2 aplicada em 15/02/2020',
    ]);
    expect(ondas.textContent).not.toContain('Vacina anual');

    // Ao passar o cursor no ponto, o tooltip mostra a vacina, a data da aplicação e o total até ali.
    expect(screen.queryByRole('tooltip')).toBeNull();
    await user.hover(pontos[1]);
    const tooltip = screen.getByRole('tooltip');
    expect(tooltip.textContent).toContain('Vacina mensal');
    expect(tooltip.textContent).toContain('Dose 2 aplicada em 15/02/2020');
    expect(tooltip.textContent).toContain('Total aplicado: 2 dose(s)');
    await user.unhover(ondas.querySelector('svg'));
    expect(screen.queryByRole('tooltip')).toBeNull();

    // Com outro filtro além do paciente, a lista fica parcial e a análise deixa de aparecer.
    await user.selectOptions(within(screen.getByRole('region', { name: 'Filtros de agendas' })).getByRole('combobox', { name: 'Situação' }), 'Realizado');
    await screen.findByRole('table');
    expect(screen.queryByRole('region', { name: 'Análise do paciente' })).toBeNull();
  });

  it('cria as doses, aplica baixa, filtra e exclui somente a agenda escolhida', async () => {
    const user = userEvent.setup();
    await renderizarPlataforma();
    await abrirPagina(user, 'Agendas');
    expect(requisicao).toHaveBeenCalledWith(`/agendas/?data=${dataHoje()}`, expect.any(Object));
    await user.click(screen.getByRole('button', { name: 'Novo agendamento', exact: true }));
    const formulario = within(screen.getByRole('region', { name: 'Cadastro de agendamento' }));
    await user.selectOptions(formulario.getByRole('combobox', { name: 'Paciente' }), '1');
    await user.selectOptions(formulario.getByRole('combobox', { name: 'Vacina' }), '1');
    await user.clear(formulario.getByLabelText('Data da primeira dose'));
    await user.type(formulario.getByLabelText('Data da primeira dose'), '2028-01-31');
    await user.type(formulario.getByLabelText('Horário'), '09:30');
    await user.click(formulario.getByRole('button', { name: 'Salvar agendamento' }));
    await screen.findByText('3 agendamento(s) criado(s). Todas as doses estão na lista abaixo.');
    expect(requisicao).toHaveBeenCalledWith('/agendas/', { method: 'POST', dados: {
      usuario: 1, vacina: 1, data: '2028-01-31', hora: '09:30', observacoes: '',
    } });
    const primeira = await screen.findByRole('row', { name: /31\/01\/2028/ });
    expect(screen.getByRole('row', { name: /29\/02\/2028/ })).toBeTruthy();
    expect(screen.getByRole('row', { name: /31\/03\/2028/ })).toBeTruthy();
    await user.click(within(primeira).getByRole('button', { name: 'Realizar' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar' }));
    await screen.findByText('Aplicação registrada com o lote L007, validade 31/03/2027.');
    expect(requisicao).toHaveBeenCalledWith('/agendas/1/baixa/', { method: 'POST', dados: { situacao: 'Realizado' } });
    const realizada = await screen.findByRole('row', { name: /31\/01\/2028/ });
    await user.click(within(realizada).getByRole('button', { name: 'Consultar' }));
    expect(screen.getByRole('region', { name: 'Dados da agenda' }).textContent).toContain('Lote aplicadolote L007, validade 31/03/2027');
    await user.click(screen.getByRole('button', { name: 'Fechar detalhes' }));
    const segunda = await screen.findByRole('row', { name: /29\/02\/2028/ });
    await user.click(within(segunda).getByRole('button', { name: 'Cancelar agenda' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar' }));
    await screen.findByText('Agenda marcada como Cancelado.');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Situação' }), 'Cancelado');
    await waitFor(() => expect(screen.queryByRole('row', { name: /31\/01\/2028/ })).toBeNull());
    const cancelada = await screen.findByRole('row', { name: /29\/02\/2028/ });
    await user.click(within(cancelada).getByRole('button', { name: 'Consultar' }));
    expect(screen.getByRole('region', { name: 'Dados da agenda' }).textContent).toContain(dataHoje().split('-').reverse().join('/'));
    await user.click(within(cancelada).getByRole('button', { name: 'Excluir' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar' }));
    await screen.findByText('Agenda excluída.');
    expect(agendas.map((item) => item.id)).toEqual([1, 3]);
    expect(requisicao).toHaveBeenCalledWith('/agendas/2/', { method: 'DELETE' });
  });

  it('mostra o estoque no agendamento e mantém o formulário aberto quando a vacina está indisponível', async () => {
    const user = userEvent.setup();
    const indisponivel = 'Vacina indisponível: não há doses suficientes da vacina Vacina mensal em estoque. O agendamento não foi realizado.';
    lotes = [{
      id: 1, vacina: 1, vacina_titulo: 'Vacina mensal', numero: 'L001', fabricante: 'Fabricante A',
      validade: '2027-03-31', quantidade: 2, situacao_validade: 'Valido',
    }];
    requisicao.mockImplementation((caminho, opcoes = {}) => {
      if (caminho === '/agendas/' && opcoes.method === 'POST') return Promise.reject(new Error(indisponivel));
      return apiSimulada(caminho, opcoes);
    });
    await renderizarPlataforma();
    await abrirPagina(user, 'Agendas');
    await user.click(screen.getByRole('button', { name: 'Novo agendamento', exact: true }));
    const formulario = within(screen.getByRole('region', { name: 'Cadastro de agendamento' }));
    await user.selectOptions(formulario.getByRole('combobox', { name: 'Paciente' }), '1');
    await user.selectOptions(formulario.getByRole('combobox', { name: 'Vacina' }), '1');
    expect(formulario.getByText(/Estoque disponível hoje: 2 dose\(s\)\./)).toBeTruthy();
    expect(formulario.getByText(/o estoque disponível não cobre todas as doses do esquema/)).toBeTruthy();
    await user.type(formulario.getByLabelText('Horário'), '09:30');
    await user.click(formulario.getByRole('button', { name: 'Salvar agendamento' }));
    expect((await screen.findByRole('alert')).textContent).toContain(indisponivel);
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Novo agendamento');
    expect(formulario.getByLabelText('Horário').value).toBe('09:30');
    expect(agendas).toEqual([]);
  });

  it('abre cadastros e consultas em telas próprias, separadas da listagem', async () => {
    const user = userEvent.setup();
    await renderizarPlataforma();
    const cadastros = [
      ['Alergias', 'Nova alergia', '‹ Voltar para alergias'],
      ['Vacinas', 'Nova vacina', '‹ Voltar para vacinas'],
      ['Pacientes', 'Novo paciente', '‹ Voltar para pacientes'],
      ['Agendas', 'Novo agendamento', '‹ Voltar para agendas'],
    ];
    for (const [pagina, botao, voltar] of cadastros) {
      await abrirPagina(user, pagina);
      await user.click(screen.getByRole('button', { name: botao, exact: true }));
      expect(screen.getByRole('heading', { level: 1 }).textContent).toBe(botao);
      expect(screen.queryByRole('table')).toBeNull();
      await user.click(screen.getByRole('button', { name: voltar }));
      expect(screen.getByRole('table')).toBeTruthy();
    }

    await abrirPagina(user, 'Vacinas');
    await user.click(screen.getByRole('button', { name: 'Consultar' }));
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Vacina mensal');
    expect(screen.getByRole('region', { name: 'Dados da vacina' }).textContent).toContain('Descrição completa');
    expect(screen.queryByRole('table')).toBeNull();
    await user.click(screen.getByRole('button', { name: '‹ Voltar para vacinas' }));
    expect(screen.getByRole('table')).toBeTruthy();

    await abrirPagina(user, 'Pacientes');
    await user.click(screen.getByRole('button', { name: 'Consultar' }));
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Maria');
    await abrirPagina(user, 'Pacientes');
    expect(screen.queryByRole('region', { name: 'Dados do paciente' })).toBeNull();
  });

  it('fecha a confirmação e mostra o erro quando uma exclusão falha', async () => {
    const user = userEvent.setup();
    requisicao.mockImplementation((caminho, opcoes = {}) => {
      if (opcoes.method === 'DELETE') return Promise.reject(new Error('Não foi possível excluir.'));
      return apiSimulada(caminho, opcoes);
    });
    await renderizarPlataforma();
    await abrirPagina(user, 'Alergias');
    const linha = screen.getByRole('row', { name: /Ovo/ });
    await user.click(within(linha).getByRole('button', { name: 'Excluir' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar' }));
    expect((await screen.findByRole('alert')).textContent).toContain('Não foi possível excluir.');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.getByRole('row', { name: /Ovo/ })).toBeTruthy();
  });

  it('mostra falha de conexão e permite tentar novamente', async () => {
    const user = userEvent.setup();
    requisicao.mockRejectedValue(new Error('Servidor indisponível.'));
    await renderizarPlataforma();
    expect((await screen.findByRole('alert')).textContent).toContain('Servidor indisponível.');
    requisicao.mockImplementation(apiSimulada);
    await user.click(screen.getByRole('button', { name: 'Tentar novamente' }));
    await screen.findByRole('region', { name: 'Calendário de agendamentos' });
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('abre no mês e, ao clicar no dia, mostra a visão do dia por horário, dá baixa e abre as agendas desse dia', async () => {
    const user = userEvent.setup();
    const hoje = dataHoje();
    const dia = Number(hoje.split('-')[2]);
    const base = {
      usuario: 1, usuario_nome: 'Maria', vacina: 1, vacina_titulo: 'Vacina mensal',
      data: hoje, dose: 1, observacoes: '',
    };
    agendas = [
      { ...base, id: 1, hora: '09:30:00', situacao: 'Agendado', data_situacao: null, observacoes: 'Trazer cartão' },
      { ...base, id: 2, hora: '21:00:00', situacao: 'Realizado', data_situacao: hoje },
    ];
    await renderizarPlataforma();
    const calendario = await screen.findByRole('region', { name: 'Calendário de agendamentos' });
    // A altura de cada semana depende do número de semanas do mês, informado ao CSS.
    const [ano, mes] = hoje.split('-').map(Number);
    const semanas = Math.ceil(diasDoCalendario(ano, mes - 1).length / 7);
    expect(calendario.querySelector('.calendario-grade').style.getPropertyValue('--semanas')).toBe(String(semanas));
    expect(requisicao).toHaveBeenCalledWith('/agendas/', expect.any(Object));
    expect(screen.getByRole('combobox', { name: 'Visualização' }).value).toBe('Mês');
    expect(calendario.querySelector('.calendario-grade').className).not.toContain('compacto');
    expect(screen.queryByRole('region', { name: 'Agendamentos do dia' })).toBeNull();
    const celula = within(calendario).getByRole('button', { name: new RegExp(`^${dia} de .*: 2 agendamento`) });
    expect(celula.getAttribute('aria-current')).toBe('date');
    // O cabeçalho do dia mantém o número e o total; o horário e o nome ficam em partes separadas do evento.
    expect(celula.querySelector('.dia-cabecalho').textContent).toBe(`${dia}2`);
    expect(within(celula).getByText('09:30').className).toBe('evento-hora');
    expect(screen.getByRole('region', { name: 'Resumo das agendas' }).textContent).toContain('2Agendas de hoje');

    await user.click(celula);
    expect(screen.getByRole('combobox', { name: 'Visualização' }).value).toBe('Dia');
    // Na visão do dia, o minicalendário compacto fica ao lado, com o dia selecionado.
    expect(calendario.querySelector('.calendario-grade').className).toContain('compacto');
    expect(within(calendario).getByRole('button', { name: new RegExp(`^${dia} de .*: 2 agendamento`) }).getAttribute('aria-pressed')).toBe('true');
    const visaoDoDia = screen.getByRole('region', { name: 'Agendamentos do dia' });
    const faixa09 = within(visaoDoDia).getByRole('listitem', { name: '09:00: 1 agendamento(s)' });
    expect(faixa09.textContent).toContain('09:30 · Maria');
    expect(faixa09.textContent).toContain('Vacina mensal · dose 1');
    expect(faixa09.textContent).toContain('Obs.: Trazer cartão');
    expect(within(visaoDoDia).getByRole('listitem', { name: '21:00: 1 agendamento(s)' }).textContent).toContain('Realizado em');
    expect(within(visaoDoDia).getByRole('listitem', { name: '07:00: 0 agendamento(s)' })).toBeTruthy();

    await user.click(within(faixa09).getByRole('button', { name: 'Realizar' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirmar' }));
    expect(await screen.findByRole('status')).toHaveProperty('textContent', 'Maria: Aplicação registrada com o lote L007, validade 31/03/2027.');
    expect(requisicao).toHaveBeenCalledWith('/agendas/1/baixa/', { method: 'POST', dados: { situacao: 'Realizado' } });
    expect(within(faixa09).queryByRole('button', { name: 'Realizar' })).toBeNull();
    // Data da baixa, lote e validade aparecem como tags no card.
    const tags = [...faixa09.querySelectorAll('.tag')].map((tag) => tag.textContent);
    expect(tags).toEqual([`Realizado em ${hoje.split('-').reverse().join('/')}`, 'Lote L007', 'Validade 31/03/2027']);
    expect(faixa09.querySelector('.tag').className).toBe('tag realizado');

    await user.click(screen.getByRole('button', { name: 'Próximo dia' }));
    expect(visaoDoDia.textContent).toContain('0 agendamento(s)');
    await user.click(screen.getByRole('button', { name: 'Hoje' }));
    expect(visaoDoDia.textContent).toContain('09:30 · Maria');

    await user.selectOptions(screen.getByRole('combobox', { name: 'Visualização' }), 'Mês');
    expect(screen.queryByRole('region', { name: 'Agendamentos do dia' })).toBeNull();
    expect(calendario.querySelector('.calendario-grade').className).not.toContain('compacto');

    // No último dia do mês, "Próximo dia" muda o mês e recria as células; por isso, busca a célula de novo.
    const celulaDeHoje = within(calendario).getByRole('button', { name: new RegExp(`^${dia} de .*: 2 agendamento`) });
    await user.click(celulaDeHoje);
    await user.click(screen.getByRole('button', { name: 'Gerenciar este dia' }));
    await screen.findByRole('table');
    expect(requisicao).toHaveBeenCalledWith(`/agendas/?data=${hoje}`, expect.any(Object));
    expect(within(screen.getByRole('region', { name: 'Filtros de agendas' })).getByLabelText('Data').value).toBe(hoje);
  });

  it('marca os dias passados, que continuam acessíveis, e volta ao mês pela logo', async () => {
    const user = userEvent.setup();
    const dia = Number(dataHoje().split('-')[2]);
    await renderizarPlataforma();
    const calendario = await screen.findByRole('region', { name: 'Calendário de agendamentos' });
    const celulaDeHoje = within(calendario).getByRole('button', { name: new RegExp(`^${dia} de `) });
    expect(celulaDeHoje.className).not.toContain('passado');

    await user.click(screen.getByRole('button', { name: 'Mês anterior' }));
    const diaPassado = within(calendario).getByRole('button', { name: /^1 de / });
    expect(diaPassado.className).toContain('passado');
    await user.click(diaPassado);
    expect(screen.getByRole('region', { name: 'Agendamentos do dia' })).toBeTruthy();
    expect(within(calendario).getByRole('button', { name: /^1 de / }).getAttribute('aria-pressed')).toBe('true');

    await user.click(screen.getByRole('button', { name: 'SIGV: voltar ao calendário do mês' }));
    await screen.findByRole('region', { name: 'Calendário de agendamentos' });
    expect(screen.getByRole('combobox', { name: 'Visualização' }).value).toBe('Mês');
    expect(screen.queryByRole('region', { name: 'Agendamentos do dia' })).toBeNull();
  });

  it('mostra a semana por horário e o ano inteiro, e abre o dia escolhido', async () => {
    const user = userEvent.setup();
    const hoje = dataHoje();
    agendas = [{
      id: 1, usuario: 1, usuario_nome: 'Maria', vacina: 1, vacina_titulo: 'Vacina mensal',
      data: hoje, hora: '10:15:00', dose: 1, situacao: 'Agendado', data_situacao: null, observacoes: '',
    }];
    await renderizarPlataforma();
    const calendario = await screen.findByRole('region', { name: 'Calendário de agendamentos' });
    const visualizacao = screen.getByRole('combobox', { name: 'Visualização' });

    await user.selectOptions(visualizacao, 'Semana');
    const semana = screen.getByRole('region', { name: 'Agendamentos da semana' });
    const cabecalhos = within(semana).getAllByRole('button', { name: /^Abrir o dia / });
    expect(cabecalhos).toHaveLength(7);
    expect(within(semana).getByRole('button', { name: `Abrir o dia ${formatarData(hoje)}` }).getAttribute('aria-current')).toBe('date');
    expect(within(semana).getByText('10:15').closest('.semana-linha').textContent).toContain('10:00');
    expect(calendario.textContent).toContain('1 agendamento(s) neste período');
    await user.click(screen.getByRole('button', { name: 'Próxima semana' }));
    expect(within(semana).queryByText('10:15')).toBeNull();
    expect(calendario.textContent).toContain('0 agendamento(s) neste período');
    await user.click(screen.getByRole('button', { name: 'Hoje' }));

    await user.selectOptions(visualizacao, 'Ano');
    expect(within(calendario).getByRole('heading', { level: 2 }).textContent).toBe(hoje.slice(0, 4));
    expect(calendario.querySelectorAll('.calendario-ano .calendario-grade')).toHaveLength(12);
    const diaDeHoje = within(calendario).getByRole('button', { name: /: 1 agendamento/ });
    expect(diaDeHoje.getAttribute('aria-current')).toBe('date');

    await user.click(diaDeHoje);
    expect(visualizacao.value).toBe('Dia');
    const visaoDoDia = screen.getByRole('region', { name: 'Agendamentos do dia' });
    expect(within(visaoDoDia).getByRole('listitem', { name: '10:00: 1 agendamento(s)' })).toBeTruthy();

    // As setas do minicalendário trocam só o mês exibido nele; o dia aberto continua o mesmo.
    const tituloDoMini = () => within(calendario).getByRole('heading', { level: 3 }).textContent;
    const mesAberto = tituloDoMini();
    await user.click(screen.getByRole('button', { name: 'Próximo mês no minicalendário' }));
    expect(tituloDoMini()).not.toBe(mesAberto);
    expect(within(calendario).queryByRole('button', { name: /: 1 agendamento/ })).toBeNull();
    expect(within(visaoDoDia).getByRole('listitem', { name: '10:00: 1 agendamento(s)' })).toBeTruthy();
    await user.click(screen.getByRole('button', { name: 'Mês anterior no minicalendário' }));
    expect(tituloDoMini()).toBe(mesAberto);
  });
});
