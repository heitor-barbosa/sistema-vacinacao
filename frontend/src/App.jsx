import { useEffect, useState } from 'react';
import { lerSessao, sair } from './api.js';
import Agendas from './pages/Agendas.jsx';
import Alergias from './pages/Alergias.jsx';
import AreaPaciente from './pages/AreaPaciente.jsx';
import Estoque from './pages/Estoque.jsx';
import Inicio from './pages/Inicio.jsx';
import Login from './pages/Login.jsx';
import Pacientes from './pages/Pacientes.jsx';
import Vacinas from './pages/Vacinas.jsx';
import './styles.css';

const MENU = [
  { grupo: 'Visão geral', paginas: ['Início'] },
  { grupo: 'Atendimento', paginas: ['Agendas'] },
  { grupo: 'Cadastros', paginas: ['Pacientes', 'Vacinas', 'Estoque', 'Alergias'] },
];
const SEM_FILTRO = { usuario: '', data: '' };

// Ícones do menu lateral, desenhados em SVG para não exigir uma biblioteca.
const ICONES = {
  'Início': <><path d="M3 10.5 12 3l9 7.5" /><path d="M5 9.5V21h14V9.5" /><path d="M10 21v-6h4v6" /></>,
  Agendas: <><rect x="3" y="4" width="18" height="18" rx="2" /><path d="M16 2v4M8 2v4M3 10h18" /><path d="M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01" /></>,
  Pacientes: <><circle cx="9" cy="7" r="4" /><path d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2" /><path d="M16 3.13a4 4 0 0 1 0 7.75" /><path d="M21 21v-2a4 4 0 0 0-3-3.85" /></>,
  Vacinas: <><path d="m18 2 4 4" /><path d="m17 7 3-3" /><path d="M19 9 8.7 19.3c-1 1-2.5 1-3.4 0l-.6-.6c-1-1-1-2.5 0-3.4L15 5" /><path d="m9 11 4 4" /><path d="m5 19-3 3" /><path d="m14 4 6 6" /></>,
  Estoque: <><path d="M21 8 12 3 3 8v8l9 5 9-5z" /><path d="m3 8 9 5 9-5" /><path d="M12 13v8" /></>,
  Alergias: <><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" /><path d="M12 9v4M12 17h.01" /></>,
};

export default function App() {
  const [sessao, setSessao] = useState(undefined);
  const [erroAoSair, setErroAoSair] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    const voltarAoLogin = () => {
      setSessao(null);
      setErroAoSair('');
    };
    window.addEventListener('sessao-encerrada', voltarAoLogin);
    lerSessao(controller.signal)
      .then((dados) => { if (!controller.signal.aborted) setSessao(dados); })
      .catch(() => { if (!controller.signal.aborted) voltarAoLogin(); });
    return () => {
      controller.abort();
      window.removeEventListener('sessao-encerrada', voltarAoLogin);
    };
  }, []);

  async function sairDaConta() {
    setErroAoSair('');
    try {
      await sair();
    } catch (erro) {
      setErroAoSair(erro.message);
    }
  }

  if (sessao === undefined) return <p role="status">Verificando sessão…</p>;
  if (!sessao) return <Login aoEntrar={setSessao} />;
  // A API também recusa ao paciente os dados da plataforma.
  const alerta = erroAoSair && <p className="mensagem erro" role="alert">{erroAoSair}</p>;
  if (sessao.perfil === 'Paciente') return <AreaPaciente cpf={sessao.usuario} aoSair={sairDaConta} alerta={alerta} />;
  return <Plataforma operador={sessao.usuario} aoSair={sairDaConta} alerta={alerta} />;
}

function Plataforma({ operador, aoSair, alerta }) {
  const [pagina, setPagina] = useState('Início');
  const [filtroAgendas, setFiltroAgendas] = useState(SEM_FILTRO);
  // Muda a cada clique no menu para reabrir a página na sua listagem, fechando cadastros e consultas.
  const [aberturaMenu, setAberturaMenu] = useState(0);

  function abrirAgendas(filtro) {
    setFiltroAgendas({ ...SEM_FILTRO, ...filtro });
    setPagina('Agendas');
  }

  function abrirPeloMenu(nome) {
    setFiltroAgendas(SEM_FILTRO);
    setAberturaMenu((valor) => valor + 1);
    setPagina(nome);
  }

  return (
    <div className="aplicacao">
      <aside className="menu-lateral">
        {/* A marca leva ao Início, no calendário do mês. */}
        <button className="marca" onClick={() => abrirPeloMenu('Início')} aria-label="SIGV: voltar ao calendário do mês">
          <img className="marca-logo" src="/logo.svg" alt="" />
          <span>
            <span className="marca-nome">SIGV</span>
            <span className="marca-descricao">Sistema Inteligente de Gestão da Vacinação</span>
          </span>
        </button>
        <nav aria-label="Menu principal">
          {MENU.map(({ grupo, paginas }) => (
            <div className="menu-grupo" key={grupo}>
              <p className="menu-grupo-nome">{grupo}</p>
              {paginas.map((nome) => (
                <button key={nome} aria-current={pagina === nome ? 'page' : undefined} onClick={() => abrirPeloMenu(nome)}>
                  <svg className="menu-icone" viewBox="0 0 24 24" aria-hidden="true">{ICONES[nome]}</svg>
                  {nome}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="operador">
          <span className="operador-nome" title={operador}>{operador}</span>
          <button className="operador-sair" onClick={aoSair}>Sair</button>
        </div>
      </aside>
      <main>
        {alerta}
        {pagina === 'Início' && <Inicio key={aberturaMenu} verDia={(data) => abrirAgendas({ data })} />}
        {pagina === 'Agendas' && <Agendas
          key={`${aberturaMenu}|${filtroAgendas.usuario}|${filtroAgendas.data}`}
          usuarioInicial={filtroAgendas.usuario}
          dataInicial={filtroAgendas.data}
        />}
        {pagina === 'Pacientes' && <Pacientes key={aberturaMenu} verAgendas={(usuario) => abrirAgendas({ usuario: String(usuario) })} />}
        {pagina === 'Vacinas' && <Vacinas key={aberturaMenu} />}
        {pagina === 'Estoque' && <Estoque key={aberturaMenu} />}
        {pagina === 'Alergias' && <Alergias key={aberturaMenu} />}
      </main>
    </div>
  );
}
