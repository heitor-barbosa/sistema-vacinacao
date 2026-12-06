const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '');
const API_NO_MESMO_HOST = new URL(API_URL, window.location.href).hostname === window.location.hostname;
const PERFIS = ['Paciente', 'Gestor', 'Administrador'];
let csrfDaApi = '';

function lerRespostaSessao(resposta) {
  const { csrf, sessao } = resposta;
  if (typeof csrf !== 'string' || !/^[a-zA-Z0-9]{64}$/.test(csrf)) {
    throw new Error('O servidor retornou uma sessão inválida.');
  }
  csrfDaApi = csrf;
  if (sessao === null) return null;
  if (typeof sessao?.usuario !== 'string' || !/^\d{11}$/.test(sessao.usuario) ||
      !PERFIS.includes(sessao.perfil)) {
    throw new Error('O servidor retornou uma sessão inválida.');
  }
  return { usuario: sessao.usuario, perfil: sessao.perfil };
}

export async function lerSessao(signal) {
  // Limpa a credencial deixada pela versão que guardava o token no navegador.
  try {
    localStorage.removeItem('sigv-sessao');
  } catch {
    // A sessão por cookie também funciona com o armazenamento local bloqueado.
  }
  return lerRespostaSessao(await requisicao('/sessao/', { signal }));
}

function encerrarSessao() {
  window.dispatchEvent(new Event('sessao-encerrada'));
}

export async function entrar(usuario, senha, captcha) {
  await lerSessao();
  const dados = { username: usuario, password: senha, captcha };
  const sessao = lerRespostaSessao(await requisicao('/sessao/', { method: 'POST', dados }));
  if (!sessao) throw new Error('O servidor retornou uma sessão inválida.');
  return sessao;
}

export async function sair() {
  await requisicao('/logout/', { method: 'POST' });
  encerrarSessao();
}

export async function requisicao(caminho, { method = 'GET', dados, signal } = {}) {
  const headers = { Accept: 'application/json' };
  if (dados !== undefined) headers['Content-Type'] = 'application/json';
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    // No mesmo host, o cookie CSRF reflete inclusive a rotação feita por outra aba.
    const csrfDoCookie = API_NO_MESMO_HOST &&
      document.cookie.match(/(?:^|;\s*)csrftoken=([a-zA-Z0-9]{32})(?:;|$)/)?.[1];
    const csrf = csrfDoCookie || csrfDaApi;
    if (csrf) headers['X-CSRFToken'] = csrf;
  }

  let resposta;
  try {
    resposta = await fetch(`${API_URL}${caminho}`, {
      method,
      headers,
      credentials: 'include',
      body: dados === undefined ? undefined : JSON.stringify(dados),
      signal,
    });
  } catch (erro) {
    if (erro.name === 'AbortError') throw erro;
    throw new Error('Não foi possível conectar ao servidor. Verifique a conexão e tente novamente.');
  }

  // A API recusou a credencial; o operador precisa entrar de novo.
  if (resposta.status === 401) {
    encerrarSessao();
    throw new Error('Sua sessão expirou. Entre novamente.');
  }

  if (resposta.status === 204) return null;
  const conteudo = await resposta.json().catch((erro) => {
    if (erro.name === 'AbortError') throw erro;
    return null;
  });

  if (!resposta.ok) {
    if (conteudo && typeof conteudo === 'object') {
      const mensagens = Object.entries(conteudo).map(([campo, erros]) => {
        const mensagem = Array.isArray(erros) ? erros.join(' ') : String(erros);
        const semCampo = campo === 'detail' || campo === 'non_field_errors';
        return semCampo ? mensagem : `${campo}: ${mensagem}`;
      });
      throw new Error(mensagens.join('\n'));
    }
    throw new Error('Não foi possível concluir a operação. Tente novamente.');
  }

  if (conteudo === null) throw new Error('O servidor retornou uma resposta inesperada.');
  return conteudo;
}
