# V25.22 · IA chamada direto (sem abrir sessão e sem teto de consumo)

## Antes
1. Ao começar uma simulação com IA, a página chamava `/api/ai/session`.
2. O servidor abria uma "sessão de IA" e devolvia um token.
3. Cada resposta do candidato e cada correção somava consumo nessa sessão.
4. Com 2.000.000 de tokens (padrão, já que a produção não define limite), a IA travava com "Limite de consumo de IA desta sessão atingido".

## Agora
- A página **não abre mais sessão**: chama `/api/ai/candidate` e `/api/ai/evaluate` direto, mandando só o identificador da tentativa (`clientSessionId`).
- O servidor usa esse identificador apenas para guardar a memória de cada candidato, evitar resposta duplicada e registrar o consumo (que continua visível). Não há token nem etapa de "conectar".
- **Sem teto por padrão**: `AI_SESSION_TOKEN_LIMIT` e `AI_SESSION_CALL_LIMIT` passam a valer 0 (sem limite). Só limita se a variável for definida no EasyPanel com um número maior que 0. `AI_SESSION_COST_LIMIT_USD` continua opcional.
- Proteções que continuam: 120 requisições por minuto por IP (`AI_RATE_LIMIT_PER_MINUTE`) e, se configurado, o código de acesso (`AI_ACCESS_CODE`), agora conferido em cada chamada.
- **Tentativas em andamento** abertas no modelo antigo (com token) continuam funcionando e também ficam sem teto: basta clicar em "Tentar novamente".

## Atenção
Sem sessão, quem descobrir o endereço do servidor consegue fazer chamadas à IA (limitado a 120 por minuto por IP). Se isso virar problema, defina `AI_ACCESS_CODE` no EasyPanel.

## Arquivos
- `ai_service.py`: chamada direta por `clientSessionId`; limites 0 = sem limite.
- `03_simulacoes_completas.html`: `connectAi` não chama mais o servidor; os pedidos levam o identificador da tentativa (`aiIdent`).
- `.env.example`: limites em 0.
- `tests/test_v2516.py` (2 linhas) e novo `tests/test_v2522_ia_sem_sessao.py`. 183 testes OK.
