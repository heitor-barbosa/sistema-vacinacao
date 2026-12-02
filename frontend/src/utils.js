export const UFS = [
  'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA',
  'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN',
  'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO',
];

export const PERIODICIDADES = { 1: 'Dias', 2: 'Semanas', 3: 'Meses', 4: 'Anos' };

export function dataHoje() {
  const partes = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(new Date());
  const ano = partes.find((parte) => parte.type === 'year').value;
  const mes = partes.find((parte) => parte.type === 'month').value;
  const dia = partes.find((parte) => parte.type === 'day').value;
  return `${ano}-${mes}-${dia}`;
}

// Retorna os dias do mês (0 a 11), com null nas casas antes do primeiro dia da semana.
export function diasDoCalendario(ano, mes) {
  const casasVazias = new Date(ano, mes, 1).getDay();
  const totalDeDias = new Date(ano, mes + 1, 0).getDate();
  const vazios = Array(casasVazias).fill(null);
  const dias = Array.from({ length: totalDeDias }, (_, indice) => indice + 1);
  return [...vazios, ...dias];
}

// Exibe o CPF como 000.000.000-00; pacientes antigos podem não ter CPF.
export function formatarCpf(cpf) {
  return cpf ? cpf.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, '$1.$2.$3-$4') : '—';
}

export function formatarData(data) {
  return data ? data.split('-').reverse().join('/') : '—';
}

// Lote registrado pelo sistema na baixa Realizado (RN06); nulo nas demais agendas.
export function textoDoLote(agenda) {
  if (!agenda.lote_numero) return null;
  return `lote ${agenda.lote_numero}, validade ${formatarData(agenda.lote_validade)}`;
}

// Mensagem após a baixa: na aplicação, informa o lote usado e sua validade.
export function mensagemDaBaixa(agenda) {
  const lote = textoDoLote(agenda);
  if (lote) return `Aplicação registrada com o ${lote}.`;
  return `Agenda marcada como ${agenda.situacao}.`;
}

// Hora atual (0 a 23) no fuso usado pelo sistema.
export function horaAtual() {
  const texto = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'America/Sao_Paulo', hour: '2-digit', hourCycle: 'h23',
  }).format(new Date());
  return Number(texto);
}
