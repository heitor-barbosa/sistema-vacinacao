import { useEffect, useState } from 'react';
import { requisicao } from '../api.js';
import Mensagens from '../components/Mensagens.jsx';
import { formatarCpf, formatarData } from '../utils.js';

// Única tela do paciente: os próprios agendamentos e as vacinas já tomadas.
export default function AreaPaciente({ cpf, aoSair, alerta }) {
  const [agendas, setAgendas] = useState([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');
  const [atualizacao, setAtualizacao] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setCarregando(true);
    setErro('');
    requisicao('/agendas/minhas/', { signal: controller.signal })
      .then(setAgendas)
      .catch((e) => { if (e.name !== 'AbortError') setErro(e.message); })
      .finally(() => { if (!controller.signal.aborted) setCarregando(false); });
    return () => controller.abort();
  }, [atualizacao]);

  const tomadas = agendas.filter((agenda) => agenda.situacao === 'Realizado');
  const agendamentos = agendas.filter((agenda) => agenda.situacao !== 'Realizado');

  return (
    <div className="aplicacao">
      <aside className="menu-lateral">
        <div className="marca">
          <img className="marca-logo" src="/logo.svg" alt="" />
          <span>
            <span className="marca-nome">SIGV</span>
            <span className="marca-descricao">Sistema Inteligente de Gestão da Vacinação</span>
          </span>
        </div>
        <div className="operador">
          <span className="operador-nome">{formatarCpf(cpf)}</span>
          <button className="operador-sair" onClick={aoSair}>Sair</button>
        </div>
      </aside>
      <main>
        {alerta}
        <h1>Minhas vacinas</h1>
        <p className="subtitulo">Seus agendamentos e as vacinas que você já tomou.</p>
        <Mensagens erro={erro} carregando={carregando} tentarNovamente={() => setAtualizacao((valor) => valor + 1)} />
        {!carregando && !erro && <>
          <div className="tabela-container">
            <table>
              <caption>Meus agendamentos</caption>
              <thead><tr><th scope="col">Data</th><th scope="col">Hora</th><th scope="col">Vacina</th><th scope="col">Dose</th><th scope="col">Situação</th></tr></thead>
              <tbody>
                {agendamentos.map((agenda) => <tr key={agenda.id}>
                  <td>{formatarData(agenda.data)}</td><td>{agenda.hora.slice(0, 5)}</td><td>{agenda.vacina_titulo}</td><td>{agenda.dose}</td><td>{agenda.situacao}</td>
                </tr>)}
                {!agendamentos.length && <tr><td colSpan={5} className="vazio">Nenhum agendamento.</td></tr>}
              </tbody>
            </table>
          </div>
          <div className="tabela-container">
            <table>
              <caption>Vacinas tomadas</caption>
              <thead><tr><th scope="col">Data da aplicação</th><th scope="col">Vacina</th><th scope="col">Dose</th></tr></thead>
              <tbody>
                {tomadas.map((agenda) => <tr key={agenda.id}>
                  <td>{formatarData(agenda.data_situacao)}</td><td>{agenda.vacina_titulo}</td><td>{agenda.dose}</td>
                </tr>)}
                {!tomadas.length && <tr><td colSpan={3} className="vazio">Nenhuma vacina tomada.</td></tr>}
              </tbody>
            </table>
          </div>
        </>}
      </main>
    </div>
  );
}
