# Central de Inteligência Comercial (rota /central)

Roda dentro do mesmo serviço do Treinamento (`server.py`), sem serviço novo, sem dependência nova e sem variável nova.

- **Página:** `central/index.html`, aberta em `/central`. Comparador de cursos, simulador, objeções, diferenciais, polos, grades e a aba **Treinamento**. É um arquivo único, com os dados embutidos.
- **Preços:** valores **estáticos**, copiados do CRM (Bwipo) em 19 e 20/12/2026 e gravados no próprio arquivo. A página **não consulta o CRM** e não tem nenhuma rota ligada a ele. Para atualizar, é preciso gerar o arquivo de novo e subir um commit. A página é pública.
- **Treinamento:** `central.py` (rotas `/api/central/treino/...`), tabelas `central_treino_itens` e `central_treino_praticas` no mesmo SQLite (`BWIPO_DB`, volume `/app/dados`).

## Acesso

- Ver perguntas, praticar e ver o ranking: aberto, sem código.
- Criar, editar e excluir itens: **Modo supervisor** na aba, com a `SUPERVISOR_PASSWORD` que já existe.
- Senha de supervisor errada repetida (10 vezes em 5 minutos, por IP) bloqueia o IP por 5 minutos. Atrás do proxy do Easypanel, mantenha `TRUST_PROXY=1` para contar por pessoa.
- Toda gravação exige JSON da mesma origem, como o restante do servidor.
- Não coloque dados pessoais de candidatos nos itens de treinamento.

## IA na Quebra de objecoes (21/12/2026)

A aba Quebra de objecoes tem uma caixa onde o consultor cola a objecao do aluno e a IA devolve a resposta ideal, a virada para a Cruzeiro, o fechamento e o que evitar. Cada cartao tambem tem o botao Melhorar com IA.

- Rotas: GET /api/central/ia/status e POST /api/central/ia/responder (corpo JSON: objecao, canal, contexto, rascunho).
- Usa a mesma chave e modelo da plataforma (OPENAI_API_KEY, OPENAI_MODEL, AI_PROVIDER). Com AI_PROVIDER=off a caixa avisa que a IA esta desativada.
- Protecoes: limite por IP (6 por minuto, 40 por hora), limite diario geral (CENTRAL_IA_LIMITE_DIA, padrao 400), codigo opcional (CENTRAL_IA_CODIGO no cabecalho X-Central-Ia), a objecao vai como dado (nao como instrucao) e a resposta passa por uma checagem de promessas proibidas (preco que nao muda, 100% on-line, 1a mensalidade gratis como certeza).
- Testes: tests/test_central_ia.py.

## Comparar grades com IA, radar de objecoes e monitor de precos (21/12/2026)

- **Grades com IA** (aba Comparador de grades): compara a grade da Cruzeiro com a da concorrente usando so o que esta cadastrado e o texto que o consultor cola. Nao le o PDF da grade da Cruzeiro. Rota POST /api/central/ia/grades.
- **Radar de objecoes**: cada objecao gerada na caixa de IA e registrada de forma anonima (e-mail, CPF, telefone e numeros longos sao removidos) na tabela central_radar. GET /api/central/radar mostra a contagem. O supervisor (senha) pode pedir cartoes novos a IA (POST radar/gerar), revisar e salvar (POST cartoes); os salvos aparecem para todos na aba Quebra de objecoes.
- **Monitor de precos** (central_monitor.py): le a lista fixa de paginas publicas em central/monitor_urls.json, guarda as linhas com preco e avisa quando mudam (resumo pela IA, se ligada). So acessa as URLs da lista, respeita robots.txt, faz 1 pedido por pagina. Paginas que mostram o preco so por JavaScript ou simulador aparecem como "sem preco no HTML" e nao geram alerta. Verificacao automatica semanal: CENTRAL_MONITOR=1 (CENTRAL_MONITOR_DIAS=7). Manual: botao "Verificar agora (supervisor)" no Comparador de cursos.
- Testes: tests/test_central_ia2.py.