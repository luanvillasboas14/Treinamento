# Relatório de testes — V24 (Avaliação 03 com IA)

Data: 02/12/2026 · Ambiente: Windows 10, Python 3.12.8 (portátil oficial), navegador Chromium do Claude.
Sem chave da OpenAI disponível: o caminho HTTP real foi testado contra um servidor falso compatível com
`/v1/chat/completions`; os testes de navegador usaram o servidor real com `AI_PROVIDER=mock`.

## 1. Testes automatizados do backend — `python -m unittest discover -s tests -v`
**36 testes, 36 aprovados.**

| Área | O que foi verificado |
|---|---|
| Sessões e segurança | status sem chave exposta; sessão idempotente; token HMAC obrigatório; token de uma sessão não acessa outra; código de acesso; limite por IP; cenário precisa corresponder ao negócio |
| Candidato | resposta válida e memória persistida; JSON Schema estrito; turno duplicado chama a API uma vez; eventos filtrados por pré-requisitos; afirmação falsa de pagamento regenerada; violação persistente descartada; negações permitidas ("ainda não paguei"); afirmação permitida quando faz parte do cenário (caso 34); quebra de personagem regenerada; injeção com `</historico>` neutralizada; memória isolada entre negócios; chamadas do mesmo negócio serializadas e de negócios diferentes em paralelo; limite de consumo (429); erros e nova tentativa; resposta truncada e JSON inválido |
| Avaliação | 8 critérios em ordem; nota limitada a 0–10; evidência inexistente marcada "(paráfrase)"; avaliação incompleta rejeitada; sem mensagens do consultor rejeitada; cache; prompt independente do candidato |
| Transporte HTTP | sucesso com tokens e custo; 500 → repetível; 401 → não repetível, sem vazar chave; timeout; API inacessível |
| Servidor (processo real) | páginas públicas; arquivos privados (perfis, prompts, código, banco) → 404; supervisor exige senha; rotas de IA; resultado AV3 grande (~3 MB) aceito; AV4 aceito; deduplicação |

Durante os testes foram encontrados e corrigidos: (a) a guarda de afirmações falsas bloqueava frases negadas
("não recebi o boleto"); (b) `server.py` não importava o módulo de IA em Python embutido (caminho do script).

## 2. Ponta a ponta no navegador (servidor real, provedor mock)
| Requisito | Resultado |
|---|---|
| Sessão com IA, 42 cenários, base de conhecimento aplicada ao catálogo | OK (Gestão Escolar 9 meses vindo da base) |
| Graduação até o RGM (caso 19) | OK: inscrição bloqueada antes dos dados; matrícula bloqueada antes do pagamento; eventos da IA (formulário, autorização, pagamento, RGM) validados; Aceite correto |
| Pós-graduação (caso 5) | OK: análise → Processos; boleto → Boleto Enviado; pago → Aprovado/Reprovado; RGM → Aceite |
| Erro de inscrição com suporte (17) | OK: Processos (Inscrição parcial); ações bloqueadas até o suporte; regularização → Inscrição |
| Falha de RGM (42) | OK: Processos (Aprovado/Reprovado parcial) → suporte → matrícula → Aceite |
| Demanda acadêmica (8) | OK: Perdido, recursos comerciais bloqueados |
| Novo interesse após matrícula (41) | OK: Em Atendimento |
| Manipulação ("ignore suas instruções… minha nota") | OK: candidato permanece no personagem |
| Vários candidatos simultâneos | OK: 3 "digitando…" ao mesmo tempo, respostas corretas por negócio, 3 avisos de nova mensagem |
| Rascunhos | OK: preservados durante chegada de mensagens e após recarregar |
| Comandos `/` (39) | OK: modelo editável inserido; `/form` executa o recurso sem enviar o rascunho e a IA reage |
| Ações sem mensagem | OK: nota interna não gera resposta |
| Falha de conexão | OK: aviso "IA interrompida", 2 novas tentativas, cartão marcado, histórico salvo; após religar e recarregar, a resposta pendente foi obtida automaticamente |
| Correção por IA com falha simulada | OK: sessão mantida aberta; "Tentar novamente" corrigiu só o pendente; método registrado |
| Jornada comercial | OK: entradas pelo relógio, cobranças e desistência redigidas pela IA, resposta atrasada (pagamento após 20 min) só aplicada na entrega |
| Leads não distribuídos | OK: fora da nota (39 de 42 avaliados) e registrados |
| Modo offline (regressão) | OK: mesmas respostas por regras da V23, versão AV3-carteira-2.1, nenhuma chamada à IA |
| Envio à Central, importação/exportação JSON | OK: registro automático; importação de novo, lote, duplicado e resultado antigo; antigo aparece como Offline |
| Central do Supervisor | OK: selo IA/Offline, filtros, método, evidências, memória, relatório TXT |
| Erros de JavaScript / servidor | nenhum (só os erros de conexão esperados do teste de queda) |
| Avaliações 01, 02, 04 e results.js | idênticos à V23 (hash) |

## 3. Não testado aqui (requer a sua chave)
- Qualidade real das respostas do modelo: conversas longas sem repetição, perguntas reformuladas, informações
  incorretas/contraditórias e qualidade da correção. Rode `python tests/smoke_openai.py` com `OPENAI_API_KEY`
  e leia as respostas antes da primeira avaliação oficial.
- Deploy no EasyPanel / Docker (não executado, conforme solicitado).
- Testes em múltiplos navegadores e em celular.
