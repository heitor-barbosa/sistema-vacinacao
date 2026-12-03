import { afterEach, expect, it, vi } from 'vitest';
import { entrar, lerSessao, requisicao, sair } from './api.js';

const sessaoValida = { token: 'ab'.repeat(20), usuario: '52998224725', perfil: 'Gestor' };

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

it('guarda a sessão no login e envia o token nas requisições seguintes', async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(new Response(JSON.stringify({ ...sessaoValida, extra: 'descartado' }), { status: 200 }))
    .mockResolvedValueOnce(new Response('[]', { status: 200 }));
  vi.stubGlobal('fetch', fetchMock);

  await entrar('operador', 'senha', 'token-do-widget');
  expect(lerSessao()).toEqual(sessaoValida);
  expect(fetchMock.mock.calls[0][1].headers.Authorization).toBeUndefined();
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ username: 'operador', password: 'senha', captcha: 'token-do-widget' });

  await requisicao('/agendas/');
  expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe(`Token ${sessaoValida.token}`);
});

it('mostra o erro de credenciais sem o nome interno do campo', async () => {
  const erro = { non_field_errors: ['Impossível fazer login com as credenciais fornecidas.'] };
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(erro), { status: 400 })));
  await expect(entrar('operador', 'errada', 'token-do-widget')).rejects.toThrow(/^Impossível fazer login com as credenciais fornecidas\.$/);
  expect(lerSessao()).toBeNull();
});

it('encerra a sessão e avisa o App quando a API recusa o token', async () => {
  localStorage.setItem('sigv-sessao', JSON.stringify(sessaoValida));
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Token inválido.' }), { status: 401 })));
  const aviso = vi.fn();
  window.addEventListener('sessao-encerrada', aviso);

  await expect(requisicao('/agendas/')).rejects.toThrow('Sua sessão expirou. Entre novamente.');
  expect(lerSessao()).toBeNull();
  expect(aviso).toHaveBeenCalledTimes(1);
  window.removeEventListener('sessao-encerrada', aviso);
});

it('sair apaga o token no servidor e no navegador', async () => {
  localStorage.setItem('sigv-sessao', JSON.stringify(sessaoValida));
  const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal('fetch', fetchMock);

  await sair();
  expect(fetchMock.mock.calls[0][0]).toMatch(/\/logout\/$/);
  expect(fetchMock.mock.calls[0][1].method).toBe('POST');
  expect(lerSessao()).toBeNull();
});

it('recusa campos inválidos antes de gravar uma sessão', async () => {
  for (const dados of [{ ...sessaoValida, token: 'inválido' }, { ...sessaoValida, usuario: {} }, { ...sessaoValida, perfil: undefined }]) {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(dados))));
    await expect(entrar('operador', 'senha', 'captcha')).rejects.toThrow('sessão inválida');
    expect(localStorage.getItem('sigv-sessao')).toBeNull();
  }
});

it('descarta sessões inválidas já armazenadas', () => {
  for (const texto of ['{', 'null', '{"token":"curto"}']) {
    localStorage.setItem('sigv-sessao', texto);
    expect(lerSessao()).toBeNull();
    expect(localStorage.getItem('sigv-sessao')).toBeNull();
  }
});
