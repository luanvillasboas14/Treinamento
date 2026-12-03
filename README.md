# Plataforma de Avaliações Bwipo — V25

Treinamento comercial (Cruzeiro do Sul · CRM Bwipo) com quatro avaliações e Central do Supervisor.
A **Avaliação 03** simula a carteira no Bwipo com candidatos interpretados por IA (OpenAI, somente pelo servidor), correção comercial por IA e motor operacional de filas, inscrição, pagamento e RGM.

| Arquivo | O que é |
|---|---|
| `index.html` | Portal das avaliações |
| `01_…`, `02_…`, `04_…` | Avaliações 01, 02 e 04 (sem IA) |
| `03_simulacoes_completas.html` | Avaliação 03 — simulador de carteira com IA |
| `supervisor.html` | Central do Supervisor (protegida por senha) |
| `server.py` | Servidor (biblioteca padrão Python 3.10+) |
| `ai_service.py` | Integração com a OpenAI, memória do candidato, validações e avaliação |
| `conhecimento/` | Base de conhecimento editável, perfis dos candidatos e exemplos de conversa |
| `prompts/` | Prompts do candidato e do avaliador |
| `tests/` | Testes automatizados (`python -m unittest discover -s tests`) e testes com a API real |
| `documentacao/` | Alterações, relatórios de testes e pendências |

## Rodar localmente
```powershell
$env:SUPERVISOR_PASSWORD = "uma-senha-forte"
$env:OPENAI_API_KEY = "<sua chave>"   # omita para o modo offline
python server.py
```
Abra `http://localhost:8080`. Supervisor: `/supervisor.html` (usuário `supervisor`).

## Deploy no EasyPanel
1. Crie (ou edite) o app com **fonte GitHub** apontando para este repositório; o build usa o `Dockerfile`. Porta **8080**.
2. **Volume persistente** em `/app/dados` (resultados e histórico da IA). Faça backup antes de cada deploy.
3. Variáveis de ambiente (modelo em `.env.example`), cadastradas no painel — nunca no repositório:
   - `SUPERVISOR_PASSWORD`, `OPENAI_API_KEY`, `OPENAI_MODEL=gpt-4.1-mini`, `TRUST_PROXY=1`
   - `ALLOW_FRAME_FROM=https://<endereço do Cockpit>` se a plataforma for exibida dentro do Cockpit EDUIT (iframe)
   - opcionais: `AI_ACCESS_CODE`, `AI_SESSION_COST_LIMIT_USD`, `FEEDBACK_CONSULTOR=imediata|liberada`, `SIM_MINUTOS_POR_MINUTO_REAL=5`
4. Domínio com HTTPS. Health check: `/health`. Conferência: `/api/config` e `/api/ai/status`.
5. Uma única réplica (SQLite).

## Segurança
- `.env`, a pasta `dados/` (dados de consultores), `python/` e `tools/` estão no `.gitignore`.
- Valores, polos, taxas e grades da base são **fictícios**, identificados como referência do treinamento.
