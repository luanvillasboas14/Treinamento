# V25.17 — Catálogo da Avaliação 03 conferido no site da Cruzeiro do Sul Virtual

Data: 07/12/2026. Fonte: catálogo público em cursos.cruzeirodosulvirtual.com.br (graduação: 134 produtos; pós-graduação).
Restauração: tag `V25.16` ou o backup em `backups/antes_catalogo_site_20261207_114718`.
AV01, AV02 e AV04 não foram alteradas. `/api/results` e `results.js` também não.

## Ofertas retiradas porque não existem no site
| id | Oferta | Situação no site |
|---|---|---|
| 2 | Administração semipresencial | só EAD |
| 6 | ADS semipresencial | só EAD (4 semestres) |
| 13 | Zootecnia | não é ofertada |
| 28 | Ciências Contábeis semipresencial | só EAD |

- No HTML as ofertas continuam no array, porque o id é a posição usada por `isGrad`. Elas ficam marcadas como `removed` e `available:false`, e `liveCatalog()` as tira do catálogo de toda sessão nova.
- Na base de conhecimento (KB-V25-1.14) as quatro ofertas foram apagadas e entraram em `cursos_nao_ofertados`.
- Zootecnia saiu de `CAMPUS_INFO`, dos modelos Bwipo 4.0 e de `locais.cursos_com_local_definido`.

## Outros ajustes conferidos no site
- **MBAs** com o nome do site: "MBA em Gerenciamento de Projetos" (9 meses) e "MBA Gestão Estratégica de Pessoas" (6 meses).
- **Pós-graduações:** as durações deixaram de ser "(a confirmar)".
- **Enfermagem:** o site vende EAD só para quem vai retomar o curso ou se transferir. O caso da Ana, aluna nova, continua como "curso fora da oferta".
- **ADS:** a duração de reserva passou para 4 semestres.

## Cenários e perfis
| Caso | Antes | Agora |
|---|---|---|
| Eva Torres (9) | preço do semipresencial | Administração EAD, R$ 156 contra R$ 129 da concorrente; limite R$ 140 |
| Ravi Dias (10) | — | pede ADS semipresencial, que não existe; o consultor precisa apresentar o EAD. Só pode estudar à noite |
| Otávio Luz (12) | Zootecnia | quer só Zootecnia; o certo é informar que não é ofertada |
| Yasmin Melo (19) | ADS semipresencial | ADS EAD |
| Isa Gomes (23) | Administração semipresencial | Administração EAD |
| Dora Fonseca (27) | ADS semipresencial | Gestão Hospitalar semipresencial; o certo é informar que campus e horário serão divulgados e combinar o retorno |

## Avaliação
- `prompts/avaliador.md`: passa a ser erro dizer que existe Zootecnia ou ADS, Administração ou Ciências Contábeis semipresencial.
- Mudou a forma de reconhecer que o consultor informou "curso não ofertado", no offline e no mock (`ai_service.py`). "Só no semipresencial" deixou de contar como resposta certa.

## Testes
- Novo `tests/test_v2517.py` com 7 testes.
- Ajustados `test_v2510`, `test_v2511`, `test_v2514` e `test_v2515`.
- Resultado: 145 testes, todos OK.
- As fixtures de `test_ai_service` e dos smokes ainda citam "ADS semipresencial" como texto de exemplo. Não afeta a avaliação.

## Observação
Sessões já em andamento (salvas no navegador) mantêm o catálogo antigo. Sessões novas já usam o catálogo corrigido.
