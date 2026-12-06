import { beforeEach, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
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
  lerSessao.mockResolvedValue(null);
  requisicao.mockResolvedValue([]);
});

it('sem sessão mostra somente a tela de login, sem dados da plataforma', async () => {
  render(<App />);
  expect(await screen.findByRole('button', { name: 'Entrar' })).toBeTruthy();
  expect(screen.queryByRole('navigation', { name: 'Menu principal' })).toBeNull();
  expect(requisicao).not.toHaveBeenCalled();
});

it('entra com usuário e senha e mostra o operador no menu', async () => {
  const user = userEvent.setup();
  entrar.mockResolvedValue({ usuario: 'operador' });
  render(<App />);

  await screen.findByLabelText('Usuário');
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

it('mostra ao paciente somente os próprios agendamentos e as vacinas tomadas', async () => {
  lerSessao.mockResolvedValue({ usuario: '52998224725', perfil: 'Paciente' });
  requisicao.mockResolvedValue([
    { id: 1, vacina_titulo: 'Hepatite B', data: '2026-12-20', hora: '09:00:00', dose: 2, situacao: 'Agendado', data_situacao: null },
    { id: 2, vacina_titulo: 'Gripe', data: '2026-11-10', hora: '10:00:00', dose: 1, situacao: 'Realizado', data_situacao: '2026-11-11' },
  ]);
  render(<App />);

  const agendamentos = await screen.findByRole('table', { name: 'Meus agendamentos' });
  const tomadas = screen.getByRole('table', { name: 'Vacinas tomadas' });
  expect(within(agendamentos).getByText('Hepatite B')).toBeTruthy();
  expect(within(agendamentos).queryByText('Gripe')).toBeNull();
  expect(within(tomadas).getByText('Gripe')).toBeTruthy();
  expect(within(tomadas).getByText('11/11/2026')).toBeTruthy();
  expect(screen.queryByRole('navigation', { name: 'Menu principal' })).toBeNull();
  expect(requisicao.mock.calls.map(([caminho]) => caminho)).toEqual(['/agendas/minhas/']);
});

it('mostra o erro do login e continua na tela de entrada', async () => {
  const user = userEvent.setup();
  entrar.mockRejectedValue(new Error('Impossível fazer login com as credenciais fornecidas.'));
  render(<App />);

  await user.type(await screen.findByLabelText('Usuário'), 'operador');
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

  expect((await screen.findByRole('button', { name: 'Entrar' })).disabled).toBe(true);
  await user.click(screen.getByRole('button', { name: 'Sou humano' }));
  expect(screen.getByRole('button', { name: 'Entrar' }).disabled).toBe(false);
});
