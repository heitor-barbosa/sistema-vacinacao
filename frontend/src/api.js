const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '');
// Sessão do operador (token e nome), guardada no navegador até sair ou o token deixar de valer.
const CHAVE_SESSAO = 'sigv-sessao';

export function lerSessao() {
  return JSON.parse(localStorage.getItem(CHAVE_SESSAO) || 'null');
}

function encerrarSessao() {
  localStorage.removeItem(CHAVE_SESSAO);
  // Avisa o App para voltar à tela de login.
  window.dispatchEvent(new Event('sessao-encerrada'));
}

export async function entrar(usuario, senha, captcha) {
  const dados = { username: usuario, password: senha, captcha };
  const sessao = await requisicao('/login/', { method: 'POST', dados });
  localStorage.setItem(CHAVE_SESSAO, JSON.stringify(sessao));
  return sessao;
}

export async function sair() {
  try {
    await requisicao('/logout/', { method: 'POST' });
  } finally {
    encerrarSessao();
  }
}

export async function requisicao(caminho, { method = 'GET', dados, signal } = {}) {
  const headers = { Accept: 'application/json' };
  if (dados !== undefined) headers['Content-Type'] = 'application/json';
  const sessao = lerSessao();
  if (sessao) headers.Authorization = `Token ${sessao.token}`;

  let resposta;
  try {
    resposta = await fetch(`${API_URL}${caminho}`, {
      method,
      headers,
      body: dados === undefined ? undefined : JSON.stringify(dados),
      signal,
    });
  } catch (erro) {
    if (erro.name === 'AbortError') throw erro;
    throw new Error('Não foi possível conectar ao servidor. Verifique a conexão e tente novamente.');
  }

  // Token ausente ou inválido: a API recusa tudo e o operador precisa entrar de novo.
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
