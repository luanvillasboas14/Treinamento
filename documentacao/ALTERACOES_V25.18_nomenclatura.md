# V25.18 — Nova nomenclatura dos cursos no portal

Data: 07/12/2026. Fonte: comunicado interno ("Os cursos abaixo estão com novas nomenclaturas no portal").
Restauração: tag `V25.17`. AV01, AV02 e AV04 não foram alteradas.

| Nome antigo (portal/Bwipo) | Nome novo | Situação no simulador |
|---|---|---|
| Cibersegurança | Segurança Cibernética | já usava o nome novo; nota na base |
| Eventos | Gestão de Eventos | já usava o nome novo; nota na base |
| Perícia Judicial e Extrajudicial | Investigação e Perícia Judicial | já usava o nome novo; nota na base |
| Produção Midiática | Produção Multimídia | já usava o nome novo; continua indisponível, porque não há preço confirmado |
| Serviços Jurídicos e Notariais | Serviços Judiciais e Notariais | **renomeado** (antes "Gestão de Serviços Judiciais e Notariais") |

## Arquivos
- `03_simulacoes_completas.html`: o curso de id 103 agora se chama "Serviços Judiciais e Notariais".
- `conhecimento/base_conhecimento.json`:
  - versão KB-V25-1.15;
  - o curso de id 103 foi renomeado;
  - o campo `confirmacao` dos ids 101, 103, 115, 129 e 138 registra a troca de nome;
  - nova chave `nomenclatura_portal`, que liga cada nome antigo ao novo (o candidato ainda pode usar o nome antigo).
- `tests/test_v2518.py`: 3 testes novos.
- `tests/test_v2514.py`, `tests/test_v2515.py` e `tests/test_v2517.py`: versão da base atualizada.
- Resultado: 148 testes, todos OK.

## Não alterado
- O comunicado pede para informar aos candidatos que a disponibilidade está sendo ajustada. O simulador ainda não cobra essa orientação: os quatro cursos com preço continuam disponíveis no exercício.
- Os links do site (`fonte_url`) ficaram como estão.
