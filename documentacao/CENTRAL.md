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