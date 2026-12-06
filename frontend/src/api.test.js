import { afterEach, expect, it, vi } from 'vitest';
import { entrar, lerSessao, requisicao, sair } from './api.js';

const sessaoValida = { usuario: '52998224725', perfil: 'Gestor' };
const csrfInicial = 'a'.repeat(64);
const csrfAposLogin = 'b'.repeat(64);

function respostaSessao(sessao, csrf = csrfInicial) {
  return new Response(JSON.stringify({ sessao, csrf }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

it('envia JSON e preserva a lista retornada na criação de agendas', async () => {
  const resposta = [{ id: 1, dose: 1 }, { id: 2, dose: 2 }];
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(resposta), { status: 201 }));
  vi.stubGlobal('fetch', fetchMock);
  expect(await requisicao('/agendas/', { method: 'POST', dados: { usuario: 1 } })).toEqual(resposta);
  expect(fetchMock.mock.calls[0][1].body).toBe('{"usuario":1}');
  expect(fetchMock.mock.calls[0][1].headers['Content-Type']).toBe('application/json');
});

it('aceita exclusão HTTP 204 sem tentar ler JSON', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
  expect(await requisicao('/vacinas/1/', { method: 'DELETE' })).toBeNull();
});

it('apresenta as mensagens de validação devolvidas pela API', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ doses: ['Informe um número maior que zero.'] }), { status: 400 })));
  await expect(requisicao('/vacinas/', { method: 'POST', dados: {} })).rejects.toThrow('doses: Informe um número maior que zero.');
});

it('diferencia uma falha de conexão de uma requisição cancelada', async () => {
  const fetchMock = vi.fn().mockRejectedValueOnce(new TypeError('Failed to fetch'));
  fetchMock.mockRejectedValueOnce(new DOMException('Cancelada', 'AbortError'));
  vi.stubGlobal('fetch', fetchMock);
  await expect(requisicao('/agendas/')).rejects.toThrow('Não foi possível conectar ao servidor.');
  await expect(requisicao('/agendas/')).rejects.toHaveProperty('name', 'AbortError');
});

it('entra usando CSRF e restaura a sessão consultando o servidor', async () => {
  localStorage.setItem('sigv-sessao', 'credencial-antiga');
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(respostaSessao(null))
    .mockResolvedValueOnce(respostaSessao({ ...sessaoValida, extra: 'descartado' }, csrfAposLogin))
    .mockResolvedValueOnce(new Response('[]', { status: 200 }))
    .mockResolvedValueOnce(respostaSessao(sessaoValida, csrfAposLogin));
  vi.stubGlobal('fetch', fetchMock);

  expect(await entrar('operador', 'senha', 'token-do-widget')).toEqual(sessaoValida);
  expect(fetchMock.mock.calls[1][0]).toMatch(/\/sessao\/$/);
  expect(fetchMock.mock.calls[1][1]).toMatchObject({
    credentials: 'include',
    headers: { 'X-CSRFToken': csrfInicial },
  });
  expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ username: 'operador', password: 'senha', captcha: 'token-do-widget' });
  expect(localStorage.getItem('sigv-sessao')).toBeNull();

  await requisicao('/agendas/', { method: 'POST', dados: {} });
  expect(fetchMock.mock.calls[2][1].headers).toEqual({
    Accept: 'application/json', 'Content-Type': 'application/json', 'X-CSRFToken': csrfAposLogin,
  });
  expect(await lerSessao()).toEqual(sessaoValida);
});

it('mostra o erro de credenciais sem o nome interno do campo', async () => {
  const erro = { non_field_errors: ['Impossível fazer login com as credenciais fornecidas.'] };
  vi.stubGlobal('fetch', vi.fn()
    .mockResolvedValueOnce(respostaSessao(null))
    .mockResolvedValueOnce(new Response(JSON.stringify(erro), { status: 400 })));
  await expect(entrar('operador', 'errada', 'token-do-widget')).rejects.toThrow(/^Impossível fazer login com as credenciais fornecidas\.$/);
});

it('avisa o App quando a API recusa a sessão', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Sessão inválida.' }), { status: 401 })));
  const aviso = vi.fn();
  window.addEventListener('sessao-encerrada', aviso);

  await expect(requisicao('/agendas/')).rejects.toThrow('Sua sessão expirou. Entre novamente.');
  expect(aviso).toHaveBeenCalledTimes(1);
  window.removeEventListener('sessao-encerrada', aviso);
});

it('encerra a sessão pelo servidor com CSRF', async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(respostaSessao(sessaoValida))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  vi.stubGlobal('fetch', fetchMock);
  await lerSessao();
  await sair();

  expect(fetchMock.mock.calls[1][0]).toMatch(/\/logout\/$/);
  expect(fetchMock.mock.calls[1][1]).toMatchObject({
    method: 'POST', credentials: 'include', headers: { 'X-CSRFToken': csrfInicial },
  });
});

it('recusa dados de sessão inválidos do servidor', async () => {
  for (const dados of [{ ...sessaoValida, usuario: {} }, { ...sessaoValida, perfil: undefined }]) {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respostaSessao(dados)));
    await expect(lerSessao()).rejects.toThrow('sessão inválida');
  }
});
