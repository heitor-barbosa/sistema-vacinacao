# Etapa 9 — Observabilidade com Prometheus e Grafana

A métrica escolhida é a **latência da API**, um dos quatro Golden Signals do Google. Ela é medida pelo p95 de cada rota: o tempo dentro do qual 95% das requisições são respondidas.

## Justificativa

O operador usa o sistema durante o atendimento, com o paciente presente. Se a consulta das agendas ou do estoque demora, a fila atrasa. A latência mostra esse problema diretamente.

| Golden Signal | Avaliação para o projeto |
| --- | --- |
| **Latência** | **Escolhida.** Reflete a experiência do operador e mostra qual rota está lenta. |
| Tráfego | Mostra quanto o sistema é usado, mas não se ele responde bem. Aparece no dashboard como apoio. |
| Erros | Indica falhas do servidor, que são raras no uso normal. Aparece no dashboard como apoio. |
| Saturação | É mais útil com carga alta, que não é o caso deste projeto. |

O p95 foi preferido à média porque a média esconde as requisições lentas quando a maioria é rápida.

## Como a coleta funciona

```text
API Django ── /metrics ──► Prometheus (lê a cada 5 segundos) ──► Grafana (dashboard)
```

1. O middleware em [metricas.py](../../../backend/config/metricas.py) mede o tempo de cada requisição da API e o registra no histograma `api_latencia_segundos`, com a rota e o status HTTP.
2. O Prometheus lê as medições no endereço `/metrics` do backend, conforme [prometheus.yml](../../../monitoramento/prometheus.yml).
3. O Grafana inicia com o [dashboard](../../../monitoramento/grafana/latencia-api.json) já configurado.

Consulta do painel principal, calculada sobre os últimos cinco minutos:

```promql
histogram_quantile(0.95, sum by (le, rota) (rate(api_latencia_segundos_bucket[5m])))
```

## Resultado

Em 03/12/2026, o sistema completo foi executado com Docker em um computador local. Um script fez 2.657 requisições em quatro minutos, com o banco sem cadastros e as chaves de teste do Turnstile. Nenhuma requisição falhou.

| Rota | p95 aproximado |
| --- | ---: |
| `api/login/` | 492 ms |
| `api/vacinas/` | 48 ms |
| `api/agendas/hoje/` | 44 ms |
| `api/agendas/` | 43 ms |
| `api/lotes/` | 25 ms |
| `api/alergias/` | 25 ms |
| `api/usuarios/` | 25 ms |

O login é a rota mais lenta. Ele consulta a Cloudflare para a verificação "sou humano" e confere a senha com um hash, que é lento por segurança. Os valores são estimados pelo Prometheus a partir das faixas de tempo do histograma.

![Dashboard do Grafana com a latência p95 por rota](dashboard-grafana.png)

![Prometheus lendo as métricas do backend](alvo-prometheus.png)

## Como reproduzir

Com o `.env` preenchido conforme o [guia de implantação](../../implantacao.md#monitoramento), na raiz do repositório:

```bash
docker compose --profile monitoramento up -d --build
```

Use o sistema em `http://localhost:8080` e abra o dashboard **SIGV — Latência da API** em `http://localhost:3000`.
