# SIGV — Relatório do trabalho final

**Disciplina:** Software para Persistência de Dados  
**Professor:** Elias Batista  
**Grupo:** Brenner Rodrigues, Davi Augusto, Gabriel Tessarolo Helmer e Heitor Barbosa Souza  
**Repositório:** <https://github.com/heitor-barbosa/sistema-vacinacao>

## Introdução

O SIGV (Sistema Inteligente de Gestão da Vacinação) é um sistema web de agendamento de vacinas. O grupo optou por outra linguagem, como o enunciado permite:

| Tecnologia do enunciado | Tecnologia usada |
| --- | --- |
| Hibernate/JPA | Django ORM |
| MySQL, MariaDB ou PostgreSQL | PostgreSQL |
| Servlets e JSP ou Spring Boot | Django e Django REST Framework |
| HTML, Bootstrap e JavaScript | React e CSS próprio |
| Maven | pip e npm |

Todos os sete itens do enunciado foram implementados:

| Item | Onde está no sistema |
| --- | --- |
| 1. Inclusão, exclusão e consulta | Telas Pacientes, Vacinas, Alergias e Agendas |
| 2. Listagens completas | As mesmas quatro telas |
| 3. Agendas canceladas e realizadas | Filtro de situação na tela Agendas |
| 4. Agendas do dia | Tela Agendas, que já abre no dia atual |
| 5. Baixa de uma agenda | Botões Realizar e Cancelar agenda |
| 6. Agendamentos do usuário | Botão Ver agendamentos na tela Pacientes |
| 7. Nova funcionalidade | Controle de estoque por lotes |

As telas deste relatório usam dados fictícios.

## Itens 1 e 2 — Cadastros e listagens

Cada tela mostra a listagem e permite incluir, consultar e excluir. No cadastro do paciente, sexo e UF são escolhidos em listas, e é possível marcar nenhuma, uma ou várias alergias.

![Listagem de pacientes](imagens/pacientes.png)

![Listagem de vacinas](imagens/vacinas.png)

![Listagem de alergias](imagens/alergias.png)

## Itens 3, 4 e 5 — Agendas do dia, filtros e baixa

A tela Agendas abre nas agendas do dia. As agendadas aparecem primeiro, depois as realizadas e, por fim, as canceladas. Os filtros permitem ver só uma situação.

Os botões **Realizar** e **Cancelar agenda** dão baixa. O sistema grava a data do dia em `data_situacao`.

![Agendas do dia, na ordem pedida](imagens/agendas-hoje.png)

## Geração automática das doses

Ao agendar uma vacina, o sistema cria todas as doses de acordo com a quantidade, a periodicidade e o intervalo cadastrados. O exemplo do enunciado foi reproduzido com uma vacina de 5 doses, periodicidade anual e intervalo de 3:

| Dose | Data criada |
| --- | --- |
| 1 | 08/12/2026 |
| 2 | 08/12/2029 |
| 3 | 08/12/2032 |
| 4 | 08/12/2035 |
| 5 | 08/12/2038 |

As datas são sempre calculadas a partir da primeira dose. Quando o dia não existe no mês, o sistema usa o último dia válido.

## Item 6 — Agendamentos do usuário

Na tela Pacientes, o botão **Ver agendamentos** mostra data, situação, vacina e dose de cada agendamento da pessoa escolhida.

![Agendamentos de um paciente](imagens/agendamentos-paciente.png)

## Item 7 — Nova funcionalidade

A funcionalidade proposta é o **controle de estoque por lotes**. O sistema recusa um agendamento quando não há doses suficientes e, na aplicação, usa o lote que vence primeiro. A descrição e o impacto no banco estão em um documento separado, `funcionalidade-adicional.pdf`.

## Adequações do modelo de dados

As quatro tabelas do MER foram mantidas. As mudanças só acrescentam estruturas:

| Adequação | Justificativa |
| -------------------- | ---------------------------------------- |
| Campo `dose` em `agendas` | Guarda o número da dose, exigido no item 6. Calcular pela ordem das datas daria erro após uma exclusão. |
| `periodicidade` e `intervalo` podem ser nulos | Não têm sentido em vacinas de dose única. |
| Tabela `usuarios_alergias` | Permite zero ou várias alergias por paciente. |
| Tabela `lotes` e campo `lote_id` em `agendas` | Controlam o estoque do item 7. |
| Campo `cpf` em `usuarios` e tabela `contas` | Identificam o paciente e controlam o acesso ao sistema. |

O ENUM citado para Java foi representado por `TextChoices`, o recurso equivalente do Django.

## Entregáveis

| Entregável | Onde está |
| ------------------------------ | ------------------------------ |
| Código-fonte | Repositório no GitHub |
| Manual de instalação, configuração e execução | `leitame.txt` |
| Descrição do framework de persistência | `framework-persistencia.pdf` |
| Descrição da nova funcionalidade | `funcionalidade-adicional.pdf` |
| Vídeo de até 8 minutos | **[PREENCHER]** Link do vídeo |
