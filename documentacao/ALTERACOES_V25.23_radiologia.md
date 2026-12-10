# V25.23 · Radiologia removida (curso descontinuado)

A Radiologia deixou de ser ofertada. Ela foi tratada como a Zootecnia: some do catálogo da sessão, mas continua no array do código para não mudar os números das outras ofertas.

## O que mudou
- `03_simulacoes_completas.html`:
  - oferta 12 incluída em `REMOVED_OFFER_IDS`;
  - removidos o campus/horário (`CAMPUS_INFO`), o modelo "/radiologia 4.0" e a linha da Radiologia na lista de cursos conferidos no site;
  - "Informações corretas" agora diz que Radiologia e Zootecnia não são ofertadas.
- Cenário **Ana Assis** (Enfermagem, curso fora do catálogo): a alternativa da área da saúde passou a ser **Gestão Hospitalar** (oferta 15). A objeção não fala mais em "exames de imagem".
- `conhecimento/base_conhecimento.json` (KB-V25-1.16):
  - Radiologia saiu do catálogo e entrou em `cursos_nao_ofertados`;
  - informações corretas/erradas atualizadas;
  - removida da lista de cursos com local definido.
- `conhecimento/perfis_candidatos.json`: a persona da Ana considera Gestão Hospitalar.
- `prompts/avaliador.md`: passa a ser erro dizer que Radiologia ainda é ofertada.
- Testes ajustados (`test_v2510`, `test_v2511`, `test_v2514`, `test_v2515`, `test_v2517`, `test_v2518`): 183 OK.
