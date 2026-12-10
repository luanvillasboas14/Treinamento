# V25.24 · Catálogo só com cursos ativos no Bwipo

Em 10/12/2026 conferimos a lista de produtos do Bwipo (Configurações → Produtos, 880 itens). A consulta foi só de leitura: nada foi alterado no Bwipo. Depois cruzamos cada oferta disponível no simulador com o produto correspondente, pelo nome e pelo preço base.

## Resultado
Das 138 ofertas disponíveis, 132 estão ativas no Bwipo. As 6 inativas eram todas "2.0 para egressos":

| Id | Oferta no simulador | Produto no Bwipo (inativo) |
|---|---|---|
| 69 | Engenharia Ambiental 2.0 (P/ Egres Eng Produção, Elétrica e Mecânica) | Engenharia Ambiental (P/ Egresso Eng Prod Elétrica Mecânica) |
| 70 | Engenharia Ambiental 2.0 (Para Egressos de Eng. Civil) | Engenharia Ambiental (P/ Egresso Eng Civil) |
| 71 | Engenharia Ambiental 2.0 (Para Egressos de Gestão Ambiental) | Engenharia Ambiental (P/ Egresso De Gestão Ambiental) |
| 73 | Engenharia de Produção 2.0 (P/ Egres Eng Civil, Elétr e Mecânica) | Engenharia De Produção (P/ Egresso Civil, Elétrica Mecânica) |
| 74 | Engenharia de Produção 2.0 (P/ Egressos de Eng. Ambiental | Engenharia De Produção (P/ Egresso Eng Ambiental) |
| 75 | Engenharia de Produção 2.0 (Para Egressos de CST em GPI) | Engenharia De Produção (P/ Egresso Cst Em Gpi) |

Engenharia Ambiental (68) e Engenharia de Produção (11), na versão regular, continuam ativas e ofertadas. Todas as pós usadas nos cenários estão ativas.

## O que mudou
- `03_simulacoes_completas.html`:
  - os 6 ids entraram em `REMOVED_OFFER_IDS` e saem do catálogo da sessão;
  - foram removidas as linhas desses cursos na lista do site e as condições comerciais deles.
- `conhecimento/base_conhecimento.json` (KB-V25-1.17):
  - os 6 saíram do catálogo;
  - as duas famílias entraram em `cursos_nao_ofertados`.
- Testes: versão da base atualizada; novo `tests/test_v2524_bwipo_ativos.py`. 185 OK.

## Não mexido
- As ofertas indisponíveis dos cenários continuam como estão. São elas: 16 Pedagogia e 27 Administração (casos de oferta fechada) e 33–35 Enfermagem/Psicologia/Direito (cursos que não ofertamos).
- Produção Multimídia (129) está **ativa** no Bwipo, mas o simulador a trata como indisponível. Não foi alterada.
