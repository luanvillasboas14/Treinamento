# Treinamento Comercial

Plataforma de treinamento que simula o atendimento no Bwipo. A Avaliação 3 contém o fluxo do consultor, a prática guiada e o modo avaliação. A inscrição, o pagamento e o RGM do simulador usam dados fictícios.

## Onde trabalhar

- `03_simulacoes_completas.html` reúne a interface, o catálogo, as cotas, os atalhos e o fluxo de inscrição e matrícula da Avaliação 3.
- `server.py` serve a plataforma e as APIs locais. `ai_service.py` implementa o candidato e a correção por IA, além das validações correspondentes.
- `prompts/candidato.md` e `prompts/avaliador.md` orientam as respostas e a correção. `conhecimento/` contém a base de conhecimento, os perfis fictícios e os exemplos.
- `tests/` contém a suíte automatizada. `documentacao/` contém o histórico. Use o código e as regras atuais abaixo ao consultar documentos de versões antigas.

## Regras atuais

- No semipresencial, o aluno deve comparecer ao polo da turma para os encontros presenciais a partir do segundo semestre. As datas e os horários seguem o calendário da turma.
- Os atalhos `/4.0` foram removidos. Os modelos `/dados` e `/aceite` estão nas respostas rápidas da Avaliação 3.
- A inscrição exige que o consultor vincule o e-mail fictício do aluno pela opção «Entrar como cliente». Na pós-graduação, o fluxo dispensa a análise de documentos.
- O catálogo usa os produtos ativos da base do simulador, com preços e cotas conferidos no Bwipo em 14/12/2026. O relatório está em `documentacao/ATUALIZACAO_PRECOS_BWIPO_2026-12-14.md`. Ao alterar uma regra de oferta ou matrícula, confira a consistência entre a interface, a base de conhecimento e a correção por IA.

## Executar e testar

Use Python 3.10 ou superior. O servidor usa a biblioteca padrão.

Windows PowerShell

```powershell
$env:SUPERVISOR_PASSWORD = "simulador-local"
$env:AI_PROVIDER = "mock"
$env:HOST = "127.0.0.1"
python server.py
```

macOS ou Linux

```bash
HOST=127.0.0.1 AI_PROVIDER=mock SUPERVISOR_PASSWORD=simulador-local python3 server.py
```

Abra `http://127.0.0.1:8080/03_simulacoes_completas.html`. O provedor `mock` permite testar localmente o fluxo de IA sem chave. Para usar a IA real da plataforma, configure `AI_PROVIDER=openai` e forneça `OPENAI_API_KEY` no ambiente do servidor. Consulte `README.md` e `.env.example` para as demais opções.

Rode `python -m unittest discover -s tests` na raiz da pasta. No macOS ou Linux, use `python3` se necessário. Mantenha credenciais e bancos SQLite locais fora do pacote.
