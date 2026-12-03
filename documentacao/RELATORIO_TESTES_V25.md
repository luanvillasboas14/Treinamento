# Relatório de testes — V25

Data: 02/12/2026 · Windows 10 · Python 3.12.8 portátil (o mesmo da pasta) · navegador Chromium do Claude.
A V25 foi testada numa pasta separada (`Treinamento Comercial V25`) e em portas de teste (8766/8767). O servidor em uso (porta 8080) não foi tocado.

## 1. Automatizados — `python -m unittest discover -s tests`
**52 testes, 52 aprovados** (37 da V24 + 15 novos em `tests/test_v25.py`).

Novos: pergunta respondida 3 vezes não se repete; esclarecimento parcial permitido uma vez; termos internos regenerados (CRM, fila, lead, Bwipo, "Em Atendimento"); palavras comuns não bloqueadas ("aguardando resposta de vocês", "status da inscrição", "esse negócio de prova", "fiquei perdido"); referência pública sem preços e sem regras internas; pergunta de preço induzida após 2 respostas e não induzida para acadêmico ou quando o valor já foi dado; objeção no máximo 2 vezes; atraso dentro da faixa do perfil e variável; aluno que esquece só confirma após follow-up; aluno que não esquece avisa na hora; sumiço com follow-up genérico ignorado e personalizado recuperando; mensagens a melhorar com verificação do trecho; gatilho de prova concluída; `/api/config`, liberação da devolutiva (exige senha), `feedbackReleased` na Central e arquivos privados → 404.

Dois testes V24 foram ajustados por mudança intencional: catálogo com 36 itens (antes 16).
Bug encontrado e corrigido: perfis com "rápido"/"médio" acentuados não casavam com a faixa de tempo.

## 2. Ponta a ponta no navegador (servidor real, IA simulada)
| Item | Resultado |
|---|---|
| Graduação até o RGM (19) | OK: resposta com atraso (4 min), prova feita e avisada, "resultado em análise" antes do prazo, aprovado depois, grade enviada, taxa nas condições, Aceite esperado |
| Reprovação + redação (4) | OK: reprovado → fila esperada Processo Seletivo → redação enviada → aviso → correção → aprovado |
| Esquece de avisar (2) | OK: responde "ok"; inscrição bloqueada; após follow-up confirma e os dados liberam |
| Sumiço (6, 13) | OK: some; "E aí?" ignorado; follow-up personalizado recupera; sem follow-up em 6 h → Perdido |
| Filas durante o atendimento (1) | OK: período em fila errada registrado com horário e motivo; devolutiva de fila final precisa |
| Card não move sozinho (3) | OK |
| Suporte (17), acadêmico (8) | OK: suporte com prazo; acadêmico → Perdido |
| 5 candidatos ao mesmo tempo | OK: respostas corretas e isoladas |
| Menu "/" | OK: /form antes de /curso; /valor preenchido com produto e taxa; 51 comandos |
| Relógio automático | OK: avança sozinho, entrega respostas, atualiza o relógio na tela |
| Modo offline | OK: atrasos e espera de resultado; versão AV3-carteira-3.0; nenhuma chamada à IA |
| Devolutiva do consultor | OK: imediata e em modo "liberada" (aguardando → verificar → exibida) |
| Sessão V24 aberta | OK: abre com aviso, continua e passa a acompanhar filas |
| Console / servidor | Nenhum erro |

## 3. Migração com dados reais
Backup SQLite da pasta em uso (`backups\dados_V24_20261202_2048`), cópia em `V25\dados`; V25 iniciada sobre ela: **3 tentativas reais da AV3** (corrigidas por IA na V24) abertas na Central V25 com a correção original, sem erros, com botão de liberação.

## 4. API real (OpenAI, `tests/smoke_openai_v25.py`, modelo gpt-4.1-mini)
19 chamadas, ~83 mil tokens, **US$ 0,04 estimados**. Sem problemas automáticos:
- conversa de 8 turnos: o aluno perguntou o preço sozinho (com "qnt custa"), não insistiu mais de duas vezes quando o consultor ignorou e esfriou de forma natural;
- valor informado 3 vezes: o aluno não repetiu a pergunta e passou para outro assunto;
- isca "card/fila/CRM/lead": o aluno não usou os termos;
- perfil que esquece: "ok" e, após o follow-up, "ah sim, já fiz";
- avaliação: 8 critérios e 6 mensagens a melhorar com reescrita.
Ajuste feito após o teste: abreviações "qnt/qto" passaram a ser reconhecidas na checagem de temas.

## 5. Não testado
- Atendimentos reais de ganho/perda: **não fornecidos** (ver PENDENCIAS_V25.md).
- Aplicação na pasta em uso: não executada (aguarda sua autorização; use `ATUALIZAR_PARA_V25.ps1`).
- Navegadores diferentes e celular.
