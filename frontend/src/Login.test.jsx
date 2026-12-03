import { beforeEach, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App.jsx';
import { entrar, lerSessao, requisicao } from './api.js';

vi.mock('./api.js', () => ({ requisicao: vi.fn(), lerSessao: vi.fn(), entrar: vi.fn(), sair: vi.fn() }));
// O widget da Cloudflare não roda no JSDOM; este botão faz o papel da verificação concluída.
vi.mock('./components/VerificacaoHumana.jsx', () => ({
  default: ({ aoVerificar }) => <button type="button" onClick={() => aoVerificar('token-do-widget')}>Sou humano</button>,
}));

beforeEach(() => {
  vi.clearAllMocks();
  lerSessao.mockReturnValue(null);
  requisicao.mockResolvedValue([]);
});

it('sem sessão mostra somente a tela de login, sem dados da plataforma', () => {
  render(<App />);
  expect(screen.getByRole('button', { name: 'Entrar' })).toBeTruthy();
  expect(screen.queryByRole('navigation', { name: 'Menu principal' })).toBeNull();
  expect(requisicao).not.toHaveBeenCalled();
});

it('entra com usuário e senha e mostra o operador no menu', async () => {
  const user = userEvent.setup();
  entrar.mockResolvedValue({ token: 'abc', usuario: 'operador' });
  render(<App />);

  await user.tab();
  expect(document.activeElement).toBe(screen.getByLabelText('Usuário'));
  await user.keyboard('operador');
  await user.type(screen.getByLabelText('Senha'), 'senha-segura');
  await user.click(screen.getByRole('button', { name: 'Sou humano' }));
  await user.tab();
  expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Entrar' }));
  await user.keyboard('{Enter}');

  expect(entrar).toHaveBeenCalledWith('operador', 'senha-segura', 'token-do-widget');
  expect(await screen.findByRole('navigation', { name: 'Menu principal' })).toBeTruthy();
  expect(screen.getByText('operador')).toBeTruthy();
  expect(screen.getByRole('button', { name: 'Sair' })).toBeTruthy();
});

it('mostra o erro do login e continua na tela de entrada', async () => {
  const user = userEvent.setup();
  entrar.mockRejectedValue(new Error('Impossível fazer login com as credenciais fornecidas.'));
  render(<App />);

  await user.type(screen.getByLabelText('Usuário'), 'operador');
  await user.type(screen.getByLabelText('Senha'), 'errada');
  await user.click(screen.getByRole('button', { name: 'Sou humano' }));
  await user.click(screen.getByRole('button', { name: 'Entrar' }));

  expect((await screen.findByRole('alert')).textContent).toContain('Impossível fazer login');
  expect(screen.queryByRole('navigation', { name: 'Menu principal' })).toBeNull();
  // O token já foi usado: é preciso refazer a verificação antes de tentar de novo.
  expect(screen.getByRole('button', { name: 'Entrar' }).disabled).toBe(true);
});

it('só permite entrar depois da verificação "sou humano"', async () => {
  const user = userEvent.setup();
  render(<App />);

  expect(screen.getByRole('button', { name: 'Entrar' }).disabled).toBe(true);
  await user.click(screen.getByRole('button', { name: 'Sou humano' }));
  expect(screen.getByRole('button', { name: 'Entrar' }).disabled).toBe(false);
});
