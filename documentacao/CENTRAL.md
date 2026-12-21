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
- Usa a mesma chave da plataforma (OPENAI_API_KEY, AI_PROVIDER), mas o modelo e sempre o GPT-6 Luna (CENTRAL_IA_MODELO, padrao gpt-6-luna); OPENAI_MODEL nao vale para a Central. A OpenAI nao e usada para pesquisar dados; scripts/pesquisar_grades.py so roda com --mock. Com AI_PROVIDER=off a caixa avisa que a IA esta desativada.
- Protecoes: limite por IP (6 por minuto, 40 por hora), limite diario geral (CENTRAL_IA_LIMITE_DIA, padrao 400), codigo opcional (CENTRAL_IA_CODIGO no cabecalho X-Central-Ia), a objecao vai como dado (nao como instrucao) e a resposta passa por uma checagem de promessas proibidas (preco que nao muda, 100% on-line, 1a mensalidade gratis como certeza).
- Testes: tests/test_central_ia.py.

## Comparar grades com IA, radar de objecoes e monitor de precos (21/12/2026)

- **Grades com IA** (aba Comparador de grades): compara a grade da Cruzeiro com a da concorrente usando so o que esta cadastrado e o texto que o consultor cola. Nao le o PDF da grade da Cruzeiro. Rota POST /api/central/ia/grades.
- **Radar de objecoes**: cada objecao gerada na caixa de IA e registrada de forma anonima (e-mail, CPF, telefone e numeros longos sao removidos) na tabela central_radar. GET /api/central/radar mostra a contagem. O supervisor (senha) pode pedir cartoes novos a IA (POST radar/gerar), revisar e salvar (POST cartoes); os salvos aparecem para todos na aba Quebra de objecoes.
- **Monitor de precos** (central_monitor.py): le a lista fixa de paginas publicas em central/monitor_urls.json, guarda as linhas com preco e avisa quando mudam (resumo pela IA, se ligada). So acessa as URLs da lista, respeita robots.txt, faz 1 pedido por pagina. Paginas que mostram o preco so por JavaScript ou simulador aparecem como "sem preco no HTML" e nao geram alerta. Verificacao automatica semanal: vem LIGADA (para desligar, CENTRAL_MONITOR=0; intervalo em CENTRAL_MONITOR_DIAS, padrao 7). O monitor AVISA quando o preco muda; ele nao reescreve a tabela de precos da Central. Manual: botao "Verificar agora (supervisor)" no Comparador de cursos.
- Testes: tests/test_central_ia2.py.

## Comparar polos (21/12/2026)

Aba "Comparar polos": compara um polo NOSSO (com pelo menos 150 avaliacoes no Google: hoje Barra Funda, Vila Ema, Vila Prudente e Santana 2) com OUTRO polo da Cruzeiro que nao e atendido pela nossa operacao (fora dos 16 polos de polos_operacao). O consultor escreve o polo, pode informar a nota e o numero de avaliacoes que viu no Google e a IA pesquisa o polo na internet (API Responses da OpenAI com web_search_preview, mesma chave e modelo). A tela bloqueia polos que ja sao nossos. A IA nao fala mal da Cruzeiro nem do outro polo: compara atendimento, nota e volume de avaliacoes, suporte e time academico. Rota POST /api/central/ia/polos (mesmos limites de uso das outras IAs; a pesquisa na web pode custar mais). Testes: tests/test_central_polos.py.

### Google Maps na aba Comparar polos

Com GOOGLE_PLACES_API_KEY definida, a aba busca o outro polo pela API oficial do Google (Places API New, Text Search com campos de avaliacao): traz nota, numero total de avaliacoes, link do Maps e ate 5 avaliacoes publicas (amostra que o Google devolve). So aceita resultado cujo nome tenha "Cruzeiro do Sul". As avaliacoes vao para a IA como dado e aparecem na tela com autor e data; a IA resume o que dizem do atendimento. Sem a chave (ou se o Google nao achar), a aba cai para a pesquisa na internet e para a nota digitada pelo consultor. Nao se raspa o site do Google Maps (contra os termos do Google e instavel). A chave nunca e registrada em log. A API e paga por uso (ha cota gratuita mensal; confira a tabela do Google).

### Virar para fechar (polos) e buscar grades na internet

- Comparar polos: a resposta traz tambem "Roteiro para fechar com a gente" (3 a 4 passos) e "Se ele disser..." (3 falas provaveis e respostas), sem falsa urgencia.
- Comparador de grades: botao "Buscar a grade na internet" (POST /api/central/ia/grade_buscar, pesquisa web da OpenAI). Preenche a caixa com as disciplinas, mostra duracao e fonte e pede conferencia na pagina da faculdade. Se nao achar, avisa para colar manualmente. Nao grava nada: a grade achada serve para a comparacao daquele momento.

### Grades pesquisadas e ja comparadas (21/12/2026)

O robo scripts/pesquisar_grades.py pesquisou na internet (pesquisa web da OpenAI) a matriz de 10 cursos EAD na Cruzeiro e em 9 concorrentes, abriu a pagina citada (respeitando robots.txt) e mediu quantas disciplinas aparecem nela: so ficam as grades com 6+ disciplinas e pelo menos 30% de cobertura na pagina (cobertura >= 50% aparece como "conferido na pagina de origem"). O resultado fica em central/grades_pesquisadas.json e embutido no index.html (marcadores /*GRADES_PESQ*/). Para cada par Cruzeiro x concorrente com as duas grades existe uma "Comparacao pronta" feita pela IA, mostrada na aba Comparador de grades. Resultado (21/12/2026): 66 cursos EAD pesquisados em 10 faculdades; 281 de 660 grades aceitas (24 da Cruzeiro) e 102 comparacoes prontas. 4 grades foram descartadas por serem de outro curso/nivel (UniCesumar Analise de Dados e Producao Audiovisual, FMU Criminologia, Estacio Seguranca Cibernetica). As 67 comparacoes dos cursos alem dos 10 primeiros foram escritas por Claude (nao pela OpenAI, cujo saldo acabou) so a partir das listas de disciplinas, e os temas citados foram filtrados para existirem nas listas. Para atualizar: python -I scripts/pesquisar_grades.py (fases busca, busca2, comparar, embutir). Sem grade pesquisada, o botao Buscar a grade na internet continua valendo.

### Precos dos concorrentes: sem IA dentro da ferramenta

O monitor semanal de precos (central_monitor.py) so compara as paginas fixas e avisa quando muda; o resumo da mudanca e texto simples, sem OpenAI. A pesquisa e a atualizacao semanal dos precos das outras faculdades sao feitas pela sessao do Claude (tarefa agendada central-eduit-precos-semanal, segundas 9h, agentes Haiku), que altera o index.html e deixa o commit e push para o supervisor. A chave da OpenAI nao e usada para pesquisar.
