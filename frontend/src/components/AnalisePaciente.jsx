import { dataHoje } from '../utils.js';

// Painel visual das agendas de um paciente: o anel das situações e as ondas das doses aplicadas por vacina.
// Tudo é calculado a partir da lista já carregada; os gráficos usam CSS e SVG, sem biblioteca.

// Uma cor fixa por vacina, na ordem em que aparecem; nunca repetidas, por isso no máximo 8 linhas.
const CORES_DAS_VACINAS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'];

// Medidas do desenho das ondas, em unidades do viewBox do SVG.
const LARGURA = 640;
const ALTURA = 240;
const MARGEM = { topo: 12, direita: 12, base: 28, esquerda: 32 };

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
          {item.nome}: <strong>{item.valor}</strong> ({porcentagem(item.valor, total)}%)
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
  const fimRealizadas = porcentagem(itens[0].valor, total);
  const fimAgendadas = fimRealizadas + porcentagem(itens[1].valor, total);
  const anel = `conic-gradient(var(--cor-realizado) 0 ${fimRealizadas}%, var(--cor-agendado) 0 ${fimAgendadas}%, var(--cor-cancelado) 0 100%)`;
  const taxaDeCancelamento = porcentagem(itens[2].valor, total);

  return (
    <section className="analise-bloco" aria-label="Situação dos agendamentos">
      <h3>Situação dos agendamentos</h3>
      <div className="analise-situacao">
        <div className="anel" style={{ background: anel }} role="img" aria-label={`Taxa de cancelamento: ${taxaDeCancelamento}%`}>
          <span><strong>{taxaDeCancelamento}%</strong>canceladas</span>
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
    return { id, titulo: daVacina[0].vacina_titulo, cor: CORES_DAS_VACINAS[indice], valores };
  });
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

function BlocoOndas({ agendas }) {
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

  return (
    <section className="analise-bloco" aria-label="Doses aplicadas por vacina">
      <h3>Doses aplicadas por vacina</h3>
      <svg className="ondas" viewBox={`0 0 ${LARGURA} ${ALTURA}`} role="img"
        aria-label={linhas.map((linha) => `${linha.titulo}: ${linha.valores.at(-1)} dose(s) aplicada(s)`).join(', ')}>
        {marcasY.map((valor) => <g key={valor}>
          <line className="ondas-grade" x1={MARGEM.esquerda} x2={LARGURA - MARGEM.direita} y1={y(valor)} y2={y(valor)} />
          <text className="ondas-rotulo" x={MARGEM.esquerda - 8} y={y(valor) + 4} textAnchor="end">{valor}</text>
        </g>)}
        {marcasX.map(({ mes, indice }) => (
          <text className="ondas-rotulo" key={mes} x={x(indice)} y={ALTURA - 8} textAnchor="middle">{nomeDoMes(mes)}</text>
        ))}
        {linhas.map((linha) => {
          const pontos = linha.valores.map((valor, indice) => ({ x: x(indice), y: y(valor) }));
          return (
            <g key={linha.id}>
              <path className="ondas-linha" d={caminhoSuave(pontos)} stroke={linha.cor} />
              {/* Um ponto em cada mês com dose aplicada; ao passar o mouse, o navegador mostra o detalhe. */}
              {linha.valores.map((valor, indice) => (indice > 0 && valor > linha.valores[indice - 1]) && (
                <circle className="ondas-ponto" key={meses[indice]} cx={pontos[indice].x} cy={pontos[indice].y} r="5" fill={linha.cor}>
                  <title>{`${linha.titulo} · ${nomeDoMes(meses[indice])}: ${valor} dose(s) aplicada(s)`}</title>
                </circle>
              ))}
            </g>
          );
        })}
      </svg>
      <ul className="legenda legenda-ondas">
        {linhas.map((linha) => (
          <li key={linha.id}>
            <span className="legenda-cor" style={{ background: linha.cor }} />
            {linha.titulo}: <strong>{linha.valores.at(-1)}</strong> dose(s)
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
