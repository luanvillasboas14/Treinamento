# Central de Inteligência Comercial Eduit — com aba Treinamento (Postgres)

Este repositório entrega duas coisas em um só serviço:

- o site da Central (`public/index.html`, o modelo de 20/12/2026 com os preços oficiais conferidos);
- a API da 7ª aba, **Treinamento** (`server.js`), que grava perguntas, respostas-modelo e práticas dos consultores num Postgres.

## Estrutura

```
server.js        API (Express + pg) e entrega do site
public/index.html  site da Central + aba Treinamento
Dockerfile       imagem usada pelo Easypanel
package.json
.env.example     variáveis que vão no painel (não suba o .env real)
```

## 1. Subir para o GitHub

Crie um repositório **privado** na sua conta ou organização e envie estes arquivos:

```powershell
git init
git add .
git commit -m "Central com aba Treinamento"
git branch -M main
git remote add origin https://github.com/SUA-ORG/SEU-REPOSITORIO.git
git push -u origin main
```

O site traz preços internos do CRM: mantenha o repositório privado.

## 2. Criar o banco no Easypanel

1. No projeto do Easypanel: **+ Serviço → Postgres**. Dê um nome (ex.: `central-db`).
2. Abra o serviço e copie a **Connection string interna** (formato `postgres://usuario:senha@central-db:5432/banco`).

## 3. Criar o app a partir do GitHub

1. **+ Serviço → App**. Nome: `central`.
2. Aba **Origem (Source) → GitHub**: escolha o repositório e a branch `main`. Na primeira vez o Easypanel pede para conectar a conta do GitHub.
3. Aba **Build**: método **Dockerfile** (o arquivo já está na raiz).
4. Aba **Ambiente**, cole (veja `.env.example`):
   ```
   DATABASE_URL=postgres://usuario:senha@central-db:5432/banco
   TRAINING_TOKEN=uma-frase-longa-e-aleatoria
   PGSSL=false
   ```
5. Aba **Domínios e portas**: porta do app **3000**; adicione o domínio (ou use o gratuito do Easypanel) com HTTPS.
6. **Implantar (Deploy)**. Para atualizar depois: `git push` e clique em Implantar (ou ative o deploy automático/webhook do GitHub).

As tabelas são criadas sozinhas na primeira inicialização, com 5 perguntas de exemplo.

## 4. Usar a aba

Abra o endereço do Easypanel → **Treinamento** → digite seu nome e a chave `TRAINING_TOKEN` → **Entrar**. Daí dá para praticar, criar, editar e excluir itens. Passe a chave só para a equipe.

## Segurança

- Toda rota da API exige a chave no cabeçalho `x-token`; sem ela, nada é lido nem gravado.
- A chave fica no navegador de cada consultor (localStorage). Trocar `TRAINING_TOKEN` no painel e implantar invalida todas.
- Não coloque dados pessoais de candidatos nos itens. Use só dados da Central.
- O Postgres do Easypanel fica na rede interna; não abra a porta do banco para a internet.

## Rotas da API

| Método | Rota | Para quê |
|---|---|---|
| GET | `/api/health` | teste de vida (sem chave) |
| GET/POST | `/api/itens` | listar / criar item |
| PUT/DELETE | `/api/itens/:id` | editar / excluir |
| POST | `/api/praticas` | registrar prática (nota 1 a 5) |
| GET | `/api/ranking` | quem mais praticou |