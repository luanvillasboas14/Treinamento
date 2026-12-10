# Trilha comercial na central (10/12/2026)

A trilha de 5 dias ("Academia Comercial"), que rodava num site do ChatGPT, agora é servida por esta central.
O painel EDUIT mostra tudo na aba **Avaliação Comercial**: Trilha comercial, Simulações completas (AV03) e Supervisão.

## O que entrou
- `trilha/` (index.html, app.js, data.js, products.js): mesmo conteúdo do site anterior. `?painel=1` esconde o cabeçalho, e `?nome=` preenche o nome quando o campo está vazio.
- `trilha.py`: o servidor que antes ficava no ChatGPT.
  - `POST /api/trilha/progresso` `{name, device, state}`: grava o progresso (nome + identificador do navegador) e devolve os dias liberados.
  - `GET /api/trilha/atendimento-ia` → `{ready}`. `POST /api/trilha/atendimento-ia` `{caseId, history}`: candidato fictício por IA. Usa a mesma `OPENAI_API_KEY`/`OPENAI_MODEL` da AV03, limite de 30 mensagens do consultor por caso. O resumo dos casos fica no servidor.
  - `GET /api/supervisor/trilha` e `POST /api/supervisor/trilha-release` `{device, day, released}` (com a senha do supervisor).
- SQLite (`BWIPO_DB`): tabelas `trilha_progress` e `trilha_approvals`.
- `supervisor.html` (agora "Supervisão"): seção **Progresso da trilha comercial** acima dos resultados (acertos, prática, simulador de decisões, conversas com a IA, botão Liberar/Retirar liberação por dia).
- `index.html`: atalho para a trilha.
- `supervisor.html?parte=trilha` ou `?parte=simulacoes`: abre só um dos painéis. São os dois cartões da Supervisão do portal "Academia de Polos", que fica no painel EDUIT.

## Regra do avanço (igual ao site anterior)
O próximo dia só abre quando o colaborador cumpre os requisitos (90% no teste rápido, prática escrita e marcada; no Dia 5, também 80% no primeiro caso de cada atividade do simulador) **e** a supervisão libera.

## Não migrado
O progresso feito no site do ChatGPT ficou no servidor de lá.

## Testes
`tests/test_trilha.py`. A suíte toda: `python -m unittest discover -s tests`.
