import { describe, expect, it } from 'vitest';
import { diasDoCalendario, mensagemDaBaixa, textoDoLote, formatarCpf } from './utils.js';

describe('lote da aplicação', () => {
  it('informa o lote e a validade quando a aplicação foi registrada', () => {
    const agenda = { situacao: 'Realizado', lote_numero: 'L001', lote_validade: '2027-03-31' };
    expect(textoDoLote(agenda)).toBe('lote L001, validade 31/03/2027');
    expect(mensagemDaBaixa(agenda)).toBe('Aplicação registrada com o lote L001, validade 31/03/2027.');
  });

  it('não mostra lote nas agendas sem aplicação', () => {
    const agenda = { situacao: 'Cancelado', lote_numero: null, lote_validade: null };
    expect(textoDoLote(agenda)).toBeNull();
    expect(mensagemDaBaixa(agenda)).toBe('Agenda marcada como Cancelado.');
  });
});

describe('diasDoCalendario', () => {
  it('começa no dia da semana correto e respeita o tamanho do mês', () => {
    const novembro = diasDoCalendario(2026, 10);
    expect(novembro[0]).toBe(1);
    expect(novembro.length).toBe(30);
  });

  it('considera fevereiro de ano bissexto e as casas vazias', () => {
    const fevereiro = diasDoCalendario(2028, 1);
    expect(fevereiro.slice(0, 3)).toEqual([null, null, 1]);
    expect(fevereiro.at(-1)).toBe(29);
  });
});

describe('formatarCpf', () => {
  it('formata os 11 dígitos e indica pacientes sem CPF', () => {
    expect(formatarCpf('52998224725')).toBe('529.982.247-25');
    expect(formatarCpf(null)).toBe('—');
  });
});
