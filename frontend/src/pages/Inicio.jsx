import { useEffect, useState } from 'react';
import { requisicao } from '../api.js';
import { dataHoje, diasDoCalendario, formatarData, horaAtual, mensagemDaBaixa } from '../utils.js';
import Confirmacao from '../components/Confirmacao.jsx';
import Mensagens from '../components/Mensagens.jsx';

const DIAS_DA_SEMANA = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
const VISOES = ['Dia', 'Semana', 'Mês', 'Ano'];
const NAVEGACAO = {
  Dia: ['Dia anterior', 'Próximo dia'],
  Semana: ['Semana anterior', 'Próxima semana'],
  'Mês': ['Mês anterior', 'Próximo mês'],
  Ano: ['Ano anterior', 'Próximo ano'],
};
const MAXIMO_POR_DIA = 3;
const PRIMEIRA_HORA = 7;
const ULTIMA_HORA = 18;

// As datas circulam como texto AAAA-MM-DD, o mesmo formato devolvido pela API.
function chaveDoDia(ano, mes, dia) {
  const mesTexto = String(mes + 1).padStart(2, '0');
  const diaTexto = String(dia).padStart(2, '0');
  return `${ano}-${mesTexto}-${diaTexto}`;
}

function chaveDaData(data) {
  return chaveDoDia(data.getFullYear(), data.getMonth(), data.getDate());
}

function partesDaChave(chave) {
  return chave.split('-').map(Number);
}

function somarDias(chave, dias) {
  const [ano, mes, dia] = partesDaChave(chave);
  return chaveDaData(new Date(ano, mes - 1, dia + dias));
}

// Vai para o dia 1 do mês deslocado; assim, 31 de janeiro + 1 mês não pula para março.
function somarMeses(chave, meses) {
  const [ano, mes] = partesDaChave(chave);
  return chaveDaData(new Date(ano, mes - 1 + meses, 1));
}

function diasDaSemana(chave) {
  const [ano, mes, dia] = partesDaChave(chave);
  const domingo = somarDias(chave, -new Date(ano, mes - 1, dia).getDay());
  return Array.from({ length: 7 }, (_, indice) => somarDias(domingo, indice));
}

// Primeiro e último dia mostrados em cada visualização.
function periodoDaVisao(visao, chave) {
  const [ano, mes] = partesDaChave(chave);
  if (visao === 'Dia') return { inicio: chave, fim: chave };
  if (visao === 'Semana') {
    const dias = diasDaSemana(chave);
    return { inicio: dias[0], fim: dias[6] };
  }
  if (visao === 'Mês') return { inicio: chaveDoDia(ano, mes - 1, 1), fim: chaveDaData(new Date(ano, mes, 0)) };
  return { inicio: `${ano}-01-01`, fim: `${ano}-12-31` };
}

function nomeDoMes(ano, mes, formato = 'long') {
  return new Date(ano, mes, 1).toLocaleDateString('pt-BR', { month: formato });
}

// Título da barra: "1 de dezembro de 2026", "nov. – dez. de 2026", "dezembro de 2026" ou "2026".
function tituloDaVisao(visao, chave) {
  const [ano, mes, dia] = partesDaChave(chave);
  if (visao === 'Dia') return `${dia} de ${nomeDoMes(ano, mes - 1)} de ${ano}`;
  if (visao === 'Mês') return `${nomeDoMes(ano, mes - 1)} de ${ano}`;
  if (visao === 'Ano') return String(ano);

  const { inicio, fim } = periodoDaVisao('Semana', chave);
  const [anoInicio, mesInicio] = partesDaChave(inicio);
  const [anoFim, mesFim] = partesDaChave(fim);
  const mesFimCurto = nomeDoMes(anoFim, mesFim - 1, 'short');
  const mesInicioCurto = nomeDoMes(anoInicio, mesInicio - 1, 'short');
  if (mesInicio === mesFim) return `${nomeDoMes(anoFim, mesFim - 1)} de ${anoFim}`;
  if (anoInicio === anoFim) return `${mesInicioCurto} – ${mesFimCurto} de ${anoFim}`;
  return `${mesInicioCurto} de ${anoInicio} – ${mesFimCurto} de ${anoFim}`;
}

function agruparPorDia(agendas) {
  const grupos = {};
  for (const agenda of agendas) {
    if (!grupos[agenda.data]) grupos[agenda.data] = [];
    grupos[agenda.data].push(agenda);
  }
  return grupos;
}

function contarSituacao(agendas, situacao) {
  return agendas.filter((agenda) => agenda.situacao === situacao).length;
}

function horaDaAgenda(agenda) {
  return Number(agenda.hora.slice(0, 2));
}

function textoDaHora(hora) {
  return `${String(hora).padStart(2, '0')}:00`;
}

// Horas exibidas nas visões do dia e da semana: das 7h às 18h, ampliando se houver agendas fora desse período.
function horasDoDia(agendas) {
  const horasComAgenda = agendas.map(horaDaAgenda);
  const inicio = Math.min(PRIMEIRA_HORA, ...horasComAgenda);
  const fim = Math.max(ULTIMA_HORA, ...horasComAgenda);
  return Array.from({ length: fim - inicio + 1 }, (_, indice) => inicio + indice);
}

function nomeDoDia(chave) {
  const [ano, mes, dia] = partesDaChave(chave);
  return new Date(ano, mes - 1, dia).toLocaleDateString('pt-BR', { weekday: 'long' });
}

// Seta das navegações (‹ ›), desenhada em SVG como os ícones do menu.
function Seta({ direcao }) {
  const caminho = direcao === 'anterior' ? 'm15 18-6-6 6-6' : 'm9 18 6-6-6-6';
  return <svg className="seta" viewBox="0 0 24 24" aria-hidden="true"><path d={caminho} /></svg>;
}

function Evento({ agenda }) {
  return (
    <span className={`evento situacao ${agenda.situacao.toLowerCase()}`}>
      <span className="evento-hora">{agenda.hora.slice(0, 5)}</span>
      <span className="evento-nome"> {agenda.usuario_nome}</span>
    </span>
  );
}

// Grade de um mês. A versão compacta (minicalendário e visão do ano) mostra só o número e um ponto nos dias com agendas.
function GradeDoMes({ ano, mes, agendasPorDia, hoje, selecionado, compacto, abrirDia }) {
  const nome = nomeDoMes(ano, mes);
  const dias = diasDoCalendario(ano, mes);
  // O CSS divide a altura livre da janela pelo número de semanas do mês (5 ou 6).
  const semanas = Math.ceil(dias.length / 7);

  return (
    <div className={compacto ? 'calendario-grade compacto' : 'calendario-grade'} style={{ '--semanas': semanas }}>
      {DIAS_DA_SEMANA.map((dia) => <div className="calendario-semana" key={dia}>{dia}</div>)}
      {dias.map((dia, indice) => {
        if (dia === null) return <div key={`vazio-${indice}`} />;
        const chave = chaveDoDia(ano, mes, dia);
        const doDia = agendasPorDia[chave] || [];
        const restantes = doDia.length - MAXIMO_POR_DIA;
        return (
          <button
            key={chave}
            className={chave < hoje ? 'dia passado' : 'dia'}
            aria-label={`${dia} de ${nome}: ${doDia.length} agendamento(s)`}
            aria-pressed={chave === selecionado}
            aria-current={chave === hoje ? 'date' : undefined}
            onClick={() => abrirDia(chave)}
          >
            <span className="dia-cabecalho">
              <span className="dia-numero">{dia}</span>
              {doDia.length > 0 && <span className="dia-total">{doDia.length}</span>}
            </span>
            {!compacto && doDia.slice(0, MAXIMO_POR_DIA).map((agenda) => <Evento agenda={agenda} key={agenda.id} />)}
            {!compacto && restantes > 0 && <span className="evento-mais">+{restantes} mais</span>}
          </button>
        );
      })}
    </div>
  );
}

// Semana em colunas por dia e linhas por hora; o cabeçalho de cada dia abre a visão do dia.
function GradeDaSemana({ dias, agendasPorDia, hoje, abrirDia }) {
  const agendasDaSemana = dias.flatMap((chave) => agendasPorDia[chave] || []);
  const horaDeAgora = horaAtual();

  return (
    <div className="semana" role="region" aria-label="Agendamentos da semana">
      <div className="semana-linha semana-cabecalho">
        <span />
        {dias.map((chave, indice) => (
          <button
            key={chave}
            className={chave < hoje ? 'semana-dia passado' : 'semana-dia'}
            aria-label={`Abrir o dia ${formatarData(chave)}`}
            aria-current={chave === hoje ? 'date' : undefined}
            onClick={() => abrirDia(chave)}
          >
            <span className="semana-dia-nome">{DIAS_DA_SEMANA[indice]}</span>
            <span className="dia-numero">{partesDaChave(chave)[2]}</span>
          </button>
        ))}
      </div>
      {horasDoDia(agendasDaSemana).map((hora) => (
        <div className="semana-linha" key={hora}>
          <span className="faixa-rotulo">{textoDaHora(hora)}</span>
          {dias.map((chave) => {
            const daHora = (agendasPorDia[chave] || []).filter((agenda) => horaDaAgenda(agenda) === hora);
            const agora = chave === hoje && hora === horaDeAgora;
            return (
              <div className={agora ? 'semana-celula agora' : 'semana-celula'} key={chave}>
                {daHora.map((agenda) => <Evento agenda={agenda} key={agenda.id} />)}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}

export default function Inicio({ verDia }) {
  const hoje = dataHoje();

  const [agendas, setAgendas] = useState([]);
  const [visao, setVisao] = useState('Mês');
  const [referencia, setReferencia] = useState(hoje);
  // Meses que o minicalendário da visão do dia foi deslocado pelas suas setas, sem mudar o dia aberto.
  const [deslocamentoDoMini, setDeslocamentoDoMini] = useState(0);
  const [acao, setAcao] = useState(null);
  const [carregando, setCarregando] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [erroAoCarregar, setErroAoCarregar] = useState('');
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [atualizacao, setAtualizacao] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setCarregando(true);
    setErroAoCarregar('');
    requisicao('/agendas/', { signal: controller.signal })
      .then(setAgendas)
      .catch((e) => { if (e.name !== 'AbortError') setErroAoCarregar(e.message); })
      .finally(() => { if (!controller.signal.aborted) setCarregando(false); });
    return () => controller.abort();
  }, [atualizacao]);

  function irPara(chave) {
    setReferencia(chave);
    setDeslocamentoDoMini(0);
    setSucesso('');
  }

  function abrirDia(chave) {
    irPara(chave);
    setVisao('Dia');
  }

  // ‹ e › avançam um dia, uma semana, um mês ou um ano, conforme a visualização.
  function mover(deslocamento) {
    if (visao === 'Dia') irPara(somarDias(referencia, deslocamento));
    if (visao === 'Semana') irPara(somarDias(referencia, 7 * deslocamento));
    if (visao === 'Mês') irPara(somarMeses(referencia, deslocamento));
    if (visao === 'Ano') irPara(somarMeses(referencia, 12 * deslocamento));
  }

  async function baixar(agenda, situacao) {
    setErro('');
    setSucesso('');
    setOcupado(true);
    try {
      const atualizada = await requisicao(`/agendas/${agenda.id}/baixa/`, { method: 'POST', dados: { situacao } });
      setAgendas(agendas.map((item) => (item.id === atualizada.id ? atualizada : item)));
      setSucesso(`${agenda.usuario_nome}: ${mensagemDaBaixa(atualizada)}`);
    } catch (e) {
      setErro(e.message);
    } finally {
      setAcao(null);
      setOcupado(false);
    }
  }

  const agendasPorDia = agruparPorDia(agendas);
  const agendasDeHoje = agendasPorDia[hoje] || [];
  const agendasDoDia = agendasPorDia[referencia] || [];
  const [anoVisivel, mesVisivel] = partesDaChave(referencia);
  const periodo = periodoDaVisao(visao, referencia);
  const totalDoPeriodo = agendas.filter((agenda) => agenda.data >= periodo.inicio && agenda.data <= periodo.fim).length;
  const [rotuloAnterior, rotuloProximo] = NAVEGACAO[visao];
  const [anoDoMini, mesDoMini] = partesDaChave(somarMeses(referencia, deslocamentoDoMini));
  const horaDeAgora = referencia === hoje ? horaAtual() : null;
  const dadosDaGrade = { agendasPorDia, hoje, abrirDia };

  const resumo = [
    { nome: 'Agendas de hoje', valor: agendasDeHoje.length },
    { nome: 'Aguardando aplicação', valor: contarSituacao(agendas, 'Agendado') },
    { nome: 'Realizadas', valor: contarSituacao(agendas, 'Realizado') },
    { nome: 'Canceladas', valor: contarSituacao(agendas, 'Cancelado') },
  ];

  return (
    <>
      {acao && <Confirmacao
        mensagem={`Marcar a dose ${acao.agenda.dose} de "${acao.agenda.vacina_titulo}" para ${acao.agenda.usuario_nome} como ${acao.situacao}?`}
        confirmar={() => baixar(acao.agenda, acao.situacao)}
        cancelar={() => setAcao(null)} ocupado={ocupado}
      />}
      <h1>Início</h1>
      <p className="subtitulo">Acompanhe os números gerais e escolha como ver o calendário: por dia, semana, mês ou ano.</p>
      <Mensagens erro={erroAoCarregar || erro} sucesso={sucesso} carregando={carregando} tentarNovamente={() => setAtualizacao((valor) => valor + 1)} />
      {!carregando && !erroAoCarregar && <>
        <section className="resumo" aria-label="Resumo das agendas">
          {resumo.map((item) => <div className="resumo-item" key={item.nome}>
            <span className="resumo-valor">{item.valor}</span>
            <span className="resumo-nome">{item.nome}</span>
          </div>)}
        </section>
        <section className="painel calendario" aria-label="Calendário de agendamentos">
          <div className="calendario-topo">
            <div>
              <div className="calendario-navegacao">
                <h2 className="calendario-titulo">{tituloDaVisao(visao, referencia)}</h2>
                <button className="botao-icone" onClick={() => mover(-1)} aria-label={rotuloAnterior}><Seta direcao="anterior" /></button>
                <button className="botao-icone" onClick={() => mover(1)} aria-label={rotuloProximo}><Seta direcao="proximo" /></button>
              </div>
              <p className="ajuda">{totalDoPeriodo} agendamento(s) neste período</p>
            </div>
            <div className="calendario-acoes">
              <button className="botao-pilula" onClick={() => irPara(hoje)}>Hoje</button>
              <select className="botao-pilula" aria-label="Visualização" value={visao} onChange={(e) => setVisao(e.target.value)}>
                {VISOES.map((nome) => <option key={nome}>{nome}</option>)}
              </select>
            </div>
          </div>

          {visao === 'Mês' && <GradeDoMes ano={anoVisivel} mes={mesVisivel - 1} {...dadosDaGrade} />}

          {visao === 'Semana' && <GradeDaSemana dias={diasDaSemana(referencia)} {...dadosDaGrade} />}

          {visao === 'Ano' && <div className="calendario-ano">
            {Array.from({ length: 12 }, (_, mes) => (
              <div key={mes}>
                <h3 className="calendario-titulo">{nomeDoMes(anoVisivel, mes)}</h3>
                <GradeDoMes ano={anoVisivel} mes={mes} compacto {...dadosDaGrade} />
              </div>
            ))}
          </div>}

          {visao === 'Dia' && <div className="inicio-grade">
            <div>
              <div className="mini-topo">
                <h3 className="calendario-titulo">{nomeDoMes(anoDoMini, mesDoMini - 1)} de {anoDoMini}</h3>
                <button className="botao-icone" onClick={() => setDeslocamentoDoMini((valor) => valor - 1)} aria-label="Mês anterior no minicalendário"><Seta direcao="anterior" /></button>
                <button className="botao-icone" onClick={() => setDeslocamentoDoMini((valor) => valor + 1)} aria-label="Próximo mês no minicalendário"><Seta direcao="proximo" /></button>
              </div>
              <GradeDoMes ano={anoDoMini} mes={mesDoMini - 1} selecionado={referencia} compacto {...dadosDaGrade} />
            </div>
            <section aria-label="Agendamentos do dia">
              <div className="dia-topo">
                <p className="ajuda dia-semana">{nomeDoDia(referencia)} · {agendasDoDia.length} agendamento(s)</p>
                <button onClick={() => verDia(referencia)}>Gerenciar este dia</button>
              </div>
              <ol className="linha-do-tempo">
                {horasDoDia(agendasDoDia).map((hora) => {
                  const daHora = agendasDoDia.filter((agenda) => horaDaAgenda(agenda) === hora);
                  const horaTexto = textoDaHora(hora);
                  return (
                    <li key={hora} className={hora === horaDeAgora ? 'faixa-hora agora' : 'faixa-hora'} aria-label={`${horaTexto}: ${daHora.length} agendamento(s)`}>
                      <span className="faixa-rotulo">{horaTexto}</span>
                      <div className="faixa-agendas">
                        {daHora.map((agenda) => <article className={`cartao-agenda ${agenda.situacao.toLowerCase()}`} key={agenda.id}>
                          <div className="cartao-topo">
                            <strong>{agenda.hora.slice(0, 5)} · {agenda.usuario_nome}</strong>
                            <span className={`situacao ${agenda.situacao.toLowerCase()}`}>{agenda.situacao}</span>
                          </div>
                          <span>{agenda.vacina_titulo} · dose {agenda.dose}</span>
                          {/* Data da baixa, lote e validade em tags, como nos cards do estoque. */}
                          {agenda.data_situacao && <span className="tags">
                            <span className={`tag ${agenda.situacao.toLowerCase()}`}>{agenda.situacao} em {formatarData(agenda.data_situacao)}</span>
                            {agenda.lote_numero && <span className="tag" title="Lote usado na aplicação">Lote {agenda.lote_numero}</span>}
                            {agenda.lote_numero && <span className="tag" title="Validade do lote usado na aplicação">Validade {formatarData(agenda.lote_validade)}</span>}
                          </span>}
                          {agenda.observacoes && <span className="ajuda">Obs.: {agenda.observacoes}</span>}
                          {agenda.situacao === 'Agendado' && <div className="acoes">
                            <button onClick={() => setAcao({ agenda, situacao: 'Realizado' })} disabled={ocupado}>Realizar</button>
                            <button onClick={() => setAcao({ agenda, situacao: 'Cancelado' })} disabled={ocupado}>Cancelar agenda</button>
                          </div>}
                        </article>)}
                      </div>
                    </li>
                  );
                })}
              </ol>
            </section>
          </div>}
        </section>
      </>}
    </>
  );
}
