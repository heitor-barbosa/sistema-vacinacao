# Tratamento dos achados do Sonar

A [análise inicial da etapa 3](../3/analise-estatica.md) registrou 17 ocorrências no commit `723df71`.

| Achados | Técnica e mudança |
| --- | --- |
| SM01–SM06 | Remoção do foco automático nos formulários de agendas, alergias, estoque, login, pacientes e vacinas. O teclado segue a ordem dos elementos da página. |
| B01–B06 | Explicitação da intenção com `type="submit"` nos botões que enviam os seis formulários. |
| V01–V02 | Instalação exclusiva de pacotes binários com versões fixas. A imagem instala apenas as entradas de `requirements.txt` com `--no-deps`. O comando `pip check` verifica se faltou alguma dependência obrigatória ou se há incompatibilidades. Ao atualizar pacotes, a lista precisa incluir as transitivas para Linux. |
| V03 | Restrição do contexto de construção por lista permitida. O Dockerfile copia o manifesto, o ponto de entrada e os pacotes Django. O filtro admite os módulos Python, incluindo as migrations, nos diretórios da aplicação. |
| V04 | Ativação do middleware CSRF do Django. Nas views DRF do operador, a credencial é enviada explicitamente no cabeçalho Authorization. O bot usa autenticação própria por cabeçalho. A proteção do middleware se aplica às views Django sujeitas a CSRF. |
| V05 | Validação por lista permitida na gravação e na leitura da sessão. O cliente persiste apenas o token hexadecimal emitido pelo DRF e o CPF do operador. Dados inválidos do login são rejeitados e registros inválidos encontrados no navegador são descartados. O token continua acessível ao JavaScript da origem. |

Os testes do frontend cobrem o envio de formulários, o acesso por teclado no login e sessões inválidas recebidas ou armazenadas. A resolução binária para Python 3.12 em Linux retornou os mesmos 12 pacotes e versões do manifesto. A comparação da etapa 7 verificará a classificação dos achados pelo Sonar após a integração.
