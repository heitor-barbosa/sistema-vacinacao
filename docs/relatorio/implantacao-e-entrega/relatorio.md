# SIGV — Relatório do Projeto Final

**Disciplina:** Implantação e Entrega de Software — 2026/2  
**Curso:** Engenharia de Software, Instituto de Informática, Universidade Federal de Goiás  
**Professora:** Sofia Larissa da Costa Paiva  
**Grupo:** Brenner Rodrigues, Davi Augusto, Gabriel Tessarolo Helmer e Heitor Barbosa Souza  
**Repositório:** <https://github.com/heitor-barbosa/sistema-vacinacao>

## Introdução

O SIGV (Sistema Inteligente de Gestão da Vacinação) agenda vacinas e controla o estoque de doses. Ele tem uma API em Django, uma interface em React, um banco PostgreSQL e um bot do Telegram. O grupo partiu de uma primeira versão já implementada e aplicou as nove etapas do projeto final.

| Etapa | Resultado |
| --- | --- |
| 1. Repositório e versão inicial | Tag `v1.0.0` publicada |
| 2. Leitura de código | 7 dívidas técnicas identificadas |
| 3. Análise estática inicial | 17 achados no SonarQube Cloud |
| 4. Pipeline de CI/CD | Executada a cada push, com testes, análise e imagens Docker |
| 5. Refatoração | 2 pull requests |
| 6. Pipeline nas pull requests | Executada com sucesso nas 2 pull requests |
| 7. Nova análise estática | De 17 para 2 achados |
| 8. Nova versão | Tag `v2.0.0` publicada |
| 9. Observabilidade | Latência da API no Prometheus e no Grafana |

## Etapa 1 — Repositório e versão inicial

O projeto está em um repositório público no GitHub. A tag `v1.0.0` marca a versão anterior às refatorações.

![Tag v1.0.0 no GitHub](imagens/tag-v1.0.0.png)

## Etapa 2 — Leitura de código e dívida técnica

O arquivo escolhido foi `backend/vacinacao/services.py`, que reúne as regras de agendamento e estoque. Um erro nele afeta os agendamentos, o estoque e a consulta do paciente.

A técnica aplicada foi a **abstração passo a passo**: descrever o que cada bloco faz, juntar as descrições e comparar o resultado com a regra documentada. Um checklist complementou a leitura com critérios de manutenção, como acoplamento e desempenho.

A leitura mostrou que o núcleo das regras estava correto e encontrou sete dívidas técnicas:

| ID | Dívida técnica | Prioridade |
| --- | --- | --- |
| DT-01 | A listagem de vacinas fazia duas consultas SQL por vacina | Média |
| DT-02 | As regras de negócio dependiam do framework HTTP | Média |
| DT-03 | Agendas antigas sem baixa reservavam doses para sempre | Média |
| DT-04 | Prazos e situações de validade eram valores soltos no código | Baixa |
| DT-05 | O bloqueio dos lotes era pouco legível | Baixa |
| DT-06 | A causa original dos erros de data era perdida | Baixa |
| DT-07 | Cada dose era gravada em um comando separado | Baixa |

## Etapa 3 — Análise estática inicial

A ferramenta escolhida foi o **SonarQube Cloud**, que analisa o backend em Python e o frontend em JavaScript no mesmo projeto. A análise usou o commit `723df71`, que já reunia o login, o estoque e o Telegram.

| Indicador | Resultado |
| --- | ---: |
| Code smells | 6 |
| Dívida técnica estimada | 30 min |
| Bugs | 6 |
| Vulnerabilidades | 5 |
| Cobertura de testes | 91,3% |
| Duplicação | 1,1% |

Os code smells eram campos com foco automático, que prejudicam a acessibilidade. Os bugs eram botões sem tipo definido. O Quality Gate, que é o critério de aprovação do Sonar, reprovou em confiabilidade e segurança.

## Etapa 4 — Pipeline de CI/CD

A pipeline usa o GitHub Actions e é executada a cada push, em qualquer branch, e nas pull requests para `main` e `develop`.

| Ordem | O que executa | Por que está nessa posição |
| --- | --- | --- |
| 1 | Testes do backend, do frontend e do bot | Encontram erros antes das etapas mais demoradas |
| 2 | Análise do SonarQube | Precisa dos relatórios de cobertura gerados nos testes |
| 3 | Construção das imagens Docker | Só ocorre se todos os testes passarem |
| 4 | Publicação das imagens e deploy | Só ocorrem na `main`, que guarda a versão estável |

**Método escolhido:** Entrega Contínua. Cada versão aprovada na `main` gera imagens Docker prontas para implantar. O Docker foi usado para que o sistema rode da mesma forma em qualquer ambiente.

![Pipeline executada por um push fora da main e da develop](imagens/pipeline-push.png)

**Subida da aplicação:** a hospedagem escolhida é a AWS.

> **[PREENCHER]** Endereço público da aplicação, print do sistema no ar e print do job Deploy.

## Etapa 5 — Refatoração

As refatorações foram feitas em duas pull requests.

**[PR #43](https://github.com/heitor-barbosa/sistema-vacinacao/pull/43) — estoque e agendamento**

| Dívida | Técnica aplicada |
| --- | --- |
| DT-01 | Cálculo do estoque em uma consulta agregada: a listagem passou a usar duas consultas no total |
| DT-02 | Separação de camadas, com exceções próprias das regras de negócio |
| DT-04 | Substituição de valores soltos por constantes (*Replace Magic Literal*) |
| DT-05 | Extração de função (*Extract Function*) |
| DT-06 | Encadeamento de exceções |
| DT-07 | Gravação das doses em lote |

A DT-03 já havia sido resolvida antes, por uma nova regra que cancela agendas sem comparecimento.

![Pull request 43](imagens/pr-43.png)

**[PR #44](https://github.com/heitor-barbosa/sistema-vacinacao/pull/44) — achados do Sonar**

A PR removeu o foco automático, definiu o tipo dos botões, restringiu os arquivos copiados para a imagem Docker e passou a validar os dados da sessão do operador.

![Pull request 44](imagens/pr-44.png)

## Etapa 6 — Pipeline nas pull requests

A pipeline foi executada com sucesso nas duas pull requests de refatoração, antes do merge.

![Execuções da pipeline nas pull requests 43 e 44](imagens/pipeline-prs.png)

## Etapa 7 — Nova análise estática

A análise foi repetida após as refatorações, com a mesma configuração da etapa 3.

| Indicador | Antes | Depois |
| --- | ---: | ---: |
| Code smells | 6 | **0** |
| Dívida técnica estimada | 30 min | **0 min** |
| Bugs | 6 | **0** |
| Vulnerabilidades | 5 | **2** |
| **Total de achados** | **17** | **2** |
| Cobertura de testes | 91,3% | 91,4% |
| Duplicação | 1,1% | 1,1% |
| Quality Gate | Reprovado | Reprovado |

Os code smells e os bugs foram eliminados. O Quality Gate continuou reprovado somente em segurança, com nota B, quando o exigido é A. Os dois alertas restantes são:

- **Gravação da sessão no navegador:** o código já valida os dados antes de gravar, mas o Sonar manteve o alerta.
- **Dependências da imagem Docker:** as versões estão fixadas, mas o Sonar recomenda uma garantia adicional.

## Etapa 8 — Nova versão

A tag `v2.0.0` marca o código refatorado, analisado na etapa 7.

![Tag v2.0.0 no GitHub](imagens/tag-v2.0.0.png)

## Etapa 9 — Observabilidade

A métrica escolhida foi a **latência da API**, um dos quatro Golden Signals do Google. O operador usa o sistema com o paciente presente, então uma resposta lenta atrasa o atendimento. O tráfego e os erros aparecem no dashboard como apoio. A saturação ficou de fora porque é mais útil em sistemas com carga alta.

A latência é medida pelo **p95**: o tempo dentro do qual 95% das requisições são respondidas. A média foi descartada porque esconde as requisições lentas.

1. O backend mede o tempo de cada requisição.
2. O Prometheus coleta essas medições a cada 5 segundos.
3. O Grafana mostra os dados em um dashboard.

![Prometheus coletando as métricas do backend](imagens/alvo-prometheus.png)

Em um teste local com 2.657 requisições, nenhuma falhou. O login teve p95 de cerca de 0,5 segundo, porque consulta a verificação "sou humano" da Cloudflare e confere a senha. As demais rotas ficaram abaixo de 50 milissegundos.

![Dashboard do Grafana com a latência por rota](imagens/dashboard-grafana.png)

## Conclusão

As refatorações reduziram os achados da análise estática de 17 para 2, sem perda de cobertura de testes. A pipeline passou a verificar cada push, e o grupo agora consegue acompanhar o tempo de resposta do sistema. Como próximo passo, resta tratar os dois alertas de segurança para aprovar o Quality Gate.

As evidências completas de cada etapa estão na pasta [`docs/evidencias`](https://github.com/heitor-barbosa/sistema-vacinacao/tree/main/docs/evidencias) do repositório.
