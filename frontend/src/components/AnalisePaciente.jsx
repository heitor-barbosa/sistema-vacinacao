import { useEffect, useState } from 'react';
import { dataHoje, formatarData } from '../utils.js';

// Painel visual das agendas de um paciente: o anel das situações e as ondas das doses aplicadas por vacina.
// Tudo é calculado a partir da lista já carregada; os gráficos usam CSS e SVG, sem biblioteca.

// Uma cor fixa por vacina, na ordem em que aparecem; nunca repetidas, por isso no máximo 8 linhas.
const CORES_DAS_VACINAS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'];

// Medidas do desenho das ondas, em unidades do viewBox do SVG.
const LARGURA = 640;
const ALTURA = 240;
const MARGEM = { topo: 12, direita: 12, base: 28, esquerda: 32 };

// Animação de abertura: duração da contagem dos números e do desenho de cada linha, e o intervalo entre as linhas.
const DURACAO_DA_CONTAGEM = 1200;
const DURACAO_DA_LINHA = 1.4;
const ATRASO_ENTRE_LINHAS = 0.15;
// Distância, em unidades do SVG, entre as linhas sobrepostas quando se afastam sob o cursor.
const AFASTAMENTO_DAS_LINHAS = 10;

// Sem suporte a matchMedia (como nos testes) ou com "reduzir movimento" ativado no sistema, os valores aparecem prontos.
function animacoesAtivas() {
  return typeof window.matchMedia === 'function' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

// Número que sobe de 0 até o valor final, desacelerando no fim.
function Contador({ valor }) {
  const [atual, setAtual] = useState(() => (animacoesAtivas() ? 0 : valor));

  useEffect(() => {
    if (!animacoesAtivas()) {
      setAtual(valor);
      return undefined;
    }
    const inicio = performance.now();
    let quadro;
    function avancar(agora) {
      const progresso = Math.min((agora - inicio) / DURACAO_DA_CONTAGEM, 1);
      const suavizado = 1 - (1 - progresso) ** 3;
      setAtual(Math.round(valor * suavizado));
      if (progresso < 1) quadro = requestAnimationFrame(avancar);
    }
    quadro = requestAnimationFrame(avancar);
    return () => cancelAnimationFrame(quadro);
  }, [valor]);

  return atual;
}

function contarSituacao(agendas, situacao) {
  return agendas.filter((agenda) => agenda.situacao === situacao).length;
}

function porcentagem(parte, total) {
  return total ? Math.round((parte * 100) / total) : 0;
}

function Legenda({ itens, total }) {
  return (
    <ul className="legenda">
      {itens.map((item) => (
        <li key={item.nome}>
          <span className={`legenda-cor ${item.classe}`} />
          {item.nome}: <strong><Contador valor={item.valor} /></strong> (<Contador valor={porcentagem(item.valor, total)} />%)
        </li>
      ))}
    </ul>
  );
}

function BlocoSituacao({ agendas }) {
  const total = agendas.length;
  const itens = [
    { nome: 'Realizadas', valor: contarSituacao(agendas, 'Realizado'), classe: 'realizado' },
    { nome: 'Agendadas', valor: contarSituacao(agendas, 'Agendado'), classe: 'agendado' },
    { nome: 'Canceladas', valor: contarSituacao(agendas, 'Cancelado'), classe: 'cancelado' },
  ];
  // O anel usa conic-gradient: cada situação ocupa um trecho proporcional à sua quantidade.
  // O CSS recebe o gradiente pela variável --anel e o revela em giro na abertura.
  const fimRealizadas = porcentagem(itens[0].valor, total);
  const fimAgendadas = fimRealizadas + porcentagem(itens[1].valor, total);
  const anel = `conic-gradient(var(--cor-realizado) 0 ${fimRealizadas}%, var(--cor-agendado) 0 ${fimAgendadas}%, var(--cor-cancelado) 0 100%)`;
  const taxaDeCancelamento = porcentagem(itens[2].valor, total);

  return (
    <section className="analise-bloco" aria-label="Situação dos agendamentos">
      <h3>Situação dos agendamentos</h3>
      <div className="analise-situacao">
        <div className="anel" style={{ '--anel': anel }} role="img" aria-label={`Taxa de cancelamento: ${taxaDeCancelamento}%`}>
          <span><strong><Contador valor={taxaDeCancelamento} />%</strong>canceladas</span>
        </div>
        <Legenda itens={itens} total={total} />
      </div>
    </section>
  );
}

// Meses como texto AAAA-MM, do mês anterior à primeira dose aplicada (ponto de partida em zero) até o mês atual.
function mesesDoPeriodo(primeiroMes, ultimoMes) {
  const [ano, mes] = primeiroMes.split('-').map(Number);
  const meses = [];
  for (let data = new Date(ano, mes - 2, 1); ; data.setMonth(data.getMonth() + 1)) {
    const texto = `${data.getFullYear()}-${String(data.getMonth() + 1).padStart(2, '0')}`;
    meses.push(texto);
    if (texto >= ultimoMes) return meses;
  }
}

function nomeDoMes(mesTexto) {
  const [ano, mes] = mesTexto.split('-').map(Number);
  const nome = new Date(ano, mes - 1, 1).toLocaleDateString('pt-BR', { month: 'short' }).replace('.', '');
  return `${nome}/${String(ano).slice(2)}`;
}

// Para cada vacina tomada, o total de doses aplicadas até o fim de cada mês (pela data da situação).
function linhasDasVacinas(realizadas, meses) {
  const ids = [...new Set(realizadas.map((agenda) => agenda.vacina))];
  return ids.map((id, indice) => {
    const daVacina = realizadas.filter((agenda) => agenda.vacina === id);
    const valores = meses.map((mes) => daVacina.filter((agenda) => agenda.data_situacao.slice(0, 7) <= mes).length);
    return { id, titulo: daVacina[0].vacina_titulo, cor: CORES_DAS_VACINAS[indice], valores, aplicacoes: daVacina };
  });
}

// Índices dos meses em que a linha sobe, ou seja, em que houve dose aplicada.
function indicesComDose(linha) {
  return linha.valores.map((_, indice) => indice).filter((indice) => indice > 0 && linha.valores[indice] > linha.valores[indice - 1]);
}

function aplicacoesDoMes(linha, mes) {
  const doMes = linha.aplicacoes.filter((agenda) => agenda.data_situacao.startsWith(mes));
  return doMes.sort((a, b) => a.data_situacao.localeCompare(b.data_situacao));
}

function textoDaAplicacao(agenda) {
  return `Dose ${agenda.dose} aplicada em ${formatarData(agenda.data_situacao)}`;
}

// Curva suave entre os pontos: os controles ficam no meio de cada trecho, então a onda não passa dos valores reais.
function caminhoSuave(pontos) {
  const [primeiro, ...resto] = pontos;
  let caminho = `M${primeiro.x},${primeiro.y}`;
  let anterior = primeiro;
  for (const ponto of resto) {
    const meio = (anterior.x + ponto.x) / 2;
    caminho += ` C${meio},${anterior.y} ${meio},${ponto.y} ${ponto.x},${ponto.y}`;
    anterior = ponto;
  }
  return caminho;
}

// Ao passar o cursor sobre uma linha (ou focar um ponto), ela fica em destaque e o tooltip mostra a vacina
// e a data da aplicação mais próxima do cursor.
function BlocoOndas({ agendas }) {
  const [destaque, setDestaque] = useState(null);
  const realizadas = agendas.filter((agenda) => agenda.situacao === 'Realizado');
  if (!realizadas.length) {
    return (
      <section className="analise-bloco" aria-label="Doses aplicadas por vacina">
        <h3>Doses aplicadas por vacina</h3>
        <p className="ajuda">O paciente ainda não tem doses aplicadas.</p>
      </section>
    );
  }

  const primeiroMes = realizadas.map((agenda) => agenda.data_situacao.slice(0, 7)).sort()[0];
  const meses = mesesDoPeriodo(primeiroMes, dataHoje().slice(0, 7));
  const todas = linhasDasVacinas(realizadas, meses);
  const linhas = todas.slice(0, CORES_DAS_VACINAS.length);
  const maximo = Math.max(...linhas.flatMap((linha) => linha.valores));

  const larguraUtil = LARGURA - MARGEM.esquerda - MARGEM.direita;
  const alturaUtil = ALTURA - MARGEM.topo - MARGEM.base;
  const x = (indice) => MARGEM.esquerda + (indice * larguraUtil) / (meses.length - 1);
  const y = (valor) => MARGEM.topo + alturaUtil - (valor * alturaUtil) / maximo;
  const passoDoEixo = Math.ceil(maximo / 5);
  const marcasY = Array.from({ length: Math.floor(maximo / passoDoEixo) + 1 }, (_, indice) => indice * passoDoEixo);
  // No máximo 6 meses escritos no eixo horizontal, igualmente espaçados.
  const passoDosMeses = Math.ceil(meses.length / 6);
  const marcasX = meses.map((mes, indice) => ({ mes, indice })).filter(({ indice }) => indice % passoDosMeses === 0);

  // Converte a posição do cursor para as unidades do SVG e escolhe o mês com dose mais próximo dela.
  function destacarPeloCursor(evento, linha) {
    const caixa = evento.currentTarget.ownerSVGElement.getBoundingClientRect();
    const xDoCursor = ((evento.clientX - caixa.left) * LARGURA) / caixa.width;
    const distancia = (indice) => Math.abs(x(indice) - xDoCursor);
    const maisProximo = indicesComDose(linha).reduce((melhor, indice) => (distancia(indice) < distancia(melhor) ? indice : melhor));
    setDestaque({ id: linha.id, indice: maisProximo });
  }

  const linhaEmDestaque = destaque && linhas.find((linha) => linha.id === destaque.id);
  // Linhas com dose no mesmo mês e o mesmo total ficam com o ponto na mesma posição, uma sobre a outra.
  // Todas aparecem no tooltip, na ordem da legenda, e continuam acesas.
  const linhasNoPonto = linhaEmDestaque ? linhas.filter((linha) => (
    indicesComDose(linha).includes(destaque.indice)
    && linha.valores[destaque.indice] === linhaEmDestaque.valores[destaque.indice]
  )) : [];
  const idsNoPonto = linhasNoPonto.map((linha) => linha.id);

  // Enquanto o cursor está no ponto, as linhas sobrepostas se afastam na vertical, em leque centrado no ponto,
  // para que cada cor apareça; ao tirar o cursor, voltam ao lugar (a transição está no CSS).
  function deslocamentoDaLinha(linha) {
    const posicao = idsNoPonto.indexOf(linha.id);
    if (linhasNoPonto.length < 2 || posicao === -1) return 0;
    return (posicao - (linhasNoPonto.length - 1) / 2) * AFASTAMENTO_DAS_LINHAS;
  }

  return (
    <section className="analise-bloco" aria-label="Doses aplicadas por vacina">
      <h3>Doses aplicadas por vacina</h3>
      <div className="ondas-area">
        <svg className={destaque ? 'ondas com-destaque' : 'ondas'} viewBox={`0 0 ${LARGURA} ${ALTURA}`} role="group" onMouseLeave={() => setDestaque(null)}
          aria-label={linhas.map((linha) => `${linha.titulo}: ${linha.valores.at(-1)} dose(s) aplicada(s)`).join(', ')}>
          {marcasY.map((valor) => <g key={valor}>
            <line className="ondas-grade" x1={MARGEM.esquerda} x2={LARGURA - MARGEM.direita} y1={y(valor)} y2={y(valor)} />
            <text className="ondas-rotulo" x={MARGEM.esquerda - 8} y={y(valor) + 4} textAnchor="end">{valor}</text>
          </g>)}
          {marcasX.map(({ mes, indice }) => (
            <text className="ondas-rotulo" key={mes} x={x(indice)} y={ALTURA - 8} textAnchor="middle">{nomeDoMes(mes)}</text>
          ))}
          {linhas.map((linha, ordem) => {
            const pontos = linha.valores.map((valor, indice) => ({ x: x(indice), y: y(valor) }));
            const caminho = caminhoSuave(pontos);
            const apagada = destaque && !idsNoPonto.includes(linha.id);
            // Cada linha começa a se desenhar um pouco depois da anterior; pathLength="1" permite animar o traço pelo CSS.
            const atrasoDaLinha = ordem * ATRASO_ENTRE_LINHAS;
            return (
              <g key={linha.id} className={apagada ? 'ondas-serie apagada' : 'ondas-serie'}
                style={{ transform: `translateY(${deslocamentoDaLinha(linha)}px)` }}>
                <path className="ondas-linha" d={caminho} stroke={linha.cor} pathLength="1" style={{ animationDelay: `${atrasoDaLinha}s` }} />
                {/* Faixa invisível e mais larga que a linha, para facilitar passar o cursor sobre ela. */}
                <path className="ondas-alvo" d={caminho} onMouseMove={(evento) => destacarPeloCursor(evento, linha)} />
                {indicesComDose(linha).map((indice) => {
                  const ativo = idsNoPonto.includes(linha.id) && destaque.indice === indice;
                  const descricao = aplicacoesDoMes(linha, meses[indice]).map(textoDaAplicacao).join(', ');
                  // O ponto surge quando o desenho da linha chega ao seu mês.
                  const atrasoDoPonto = atrasoDaLinha + (DURACAO_DA_LINHA * indice) / (meses.length - 1);
                  return (
                    <circle
                      className="ondas-ponto" key={meses[indice]} cx={pontos[indice].x} cy={pontos[indice].y} r={ativo ? 7 : 5} fill={linha.cor}
                      style={{ animationDelay: `${atrasoDoPonto}s` }}
                      tabIndex={0} aria-label={`${linha.titulo}: ${descricao}`}
                      onMouseEnter={() => setDestaque({ id: linha.id, indice })}
                      onFocus={() => setDestaque({ id: linha.id, indice })}
                      onBlur={() => setDestaque(null)}
                    />
                  );
                })}
              </g>
            );
          })}
        </svg>
        {linhaEmDestaque && <div
          className={x(destaque.indice) > LARGURA * 0.7 ? 'ondas-tooltip a-esquerda' : 'ondas-tooltip'}
          role="tooltip"
          style={{ left: `${(x(destaque.indice) * 100) / LARGURA}%`, top: `${((y(linhaEmDestaque.valores[destaque.indice]) + deslocamentoDaLinha(linhasNoPonto[0])) * 100) / ALTURA}%` }}
        >
          {linhasNoPonto.map((linha) => (
            <div className="ondas-tooltip-vacina" key={linha.id}>
              <strong><span className="legenda-cor" style={{ background: linha.cor }} />{linha.titulo}</strong>
              {aplicacoesDoMes(linha, meses[destaque.indice]).map((agenda) => <span key={agenda.id}>{textoDaAplicacao(agenda)}</span>)}
            </div>
          ))}
          <span className="ajuda">
            {linhasNoPonto.length > 1 ? 'Total aplicado em cada vacina: ' : 'Total aplicado: '}
            {linhaEmDestaque.valores[destaque.indice]} dose(s)
          </span>
        </div>}
      </div>
      <ul className="legenda legenda-ondas">
        {linhas.map((linha) => (
          <li key={linha.id}>
            <span className="legenda-cor" style={{ background: linha.cor }} />
            {linha.titulo}: <strong><Contador valor={linha.valores.at(-1)} /></strong> dose(s)
          </li>
        ))}
      </ul>
      {todas.length > linhas.length && <p className="ajuda">Outras {todas.length - linhas.length} vacina(s) não aparecem no gráfico; veja a lista abaixo.</p>}
    </section>
  );
}

export default function AnalisePaciente({ nome, agendas }) {
  return (
    <section className="painel analise" aria-label="Análise do paciente">
      <h2>Análise de {nome}</h2>
      <p className="ajuda">Calculada a partir de todos os {agendas.length} agendamento(s) do paciente.</p>
      <div className="analise-grade">
        <BlocoSituacao agendas={agendas} />
        <BlocoOndas agendas={agendas} />
      </div>
    </section>
  );
}
