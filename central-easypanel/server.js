'use strict';
// Servidor da Central: entrega o site (public/) e a API da aba Treinamento (Postgres).
const path = require('path');
const crypto = require('crypto');
const express = require('express');
const { Pool } = require('pg');

const PORT = Number(process.env.PORT || 3000);
const TOKEN = process.env.TRAINING_TOKEN || '';
if (!process.env.DATABASE_URL) console.warn('Aviso: DATABASE_URL não definida. A API de treinamento ficará indisponível.');
if (!TOKEN) console.warn('Aviso: TRAINING_TOKEN não definido. A API de treinamento rejeitará todos os pedidos.');

const pool = process.env.DATABASE_URL
  ? new Pool({
      connectionString: process.env.DATABASE_URL,
      ssl: process.env.PGSSL === 'true' ? { rejectUnauthorized: false } : false,
      max: 5
    })
  : null;

const app = express();
app.disable('x-powered-by');
app.use(express.json({ limit: '50kb' }));

// Cabeçalhos básicos de segurança
app.use((req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader('X-Frame-Options', 'SAMEORIGIN');
  next();
});

const SCHEMA = `
CREATE TABLE IF NOT EXISTS treinamento_itens (
  id            SERIAL PRIMARY KEY,
  concorrente   TEXT NOT NULL DEFAULT 'geral',
  categoria     TEXT NOT NULL DEFAULT 'preço',
  pergunta      TEXT NOT NULL,
  resposta      TEXT NOT NULL,
  cuidado       TEXT,
  criado_em     TIMESTAMPTZ NOT NULL DEFAULT now(),
  atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS treinamento_praticas (
  id         SERIAL PRIMARY KEY,
  item_id    INTEGER NOT NULL REFERENCES treinamento_itens(id) ON DELETE CASCADE,
  consultor  TEXT NOT NULL,
  nota       SMALLINT NOT NULL CHECK (nota BETWEEN 1 AND 5),
  criado_em  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_praticas_item ON treinamento_praticas(item_id);
`;

// Exemplos iniciais (só entram se a tabela estiver vazia). Sem valores: preço sempre vem da tela de comparação.
const SEMENTES = [
  ['geral', 'preço', 'A outra faculdade me passou um valor menor por mês.',
    'Reconheça e peça a proposta completa: valor por mês depois da promoção, número de parcelas, duração da bolsa e regra de reajuste. Compare pelo custo até a conclusão do curso, usando o simulador, e não só pela primeira parcela.',
    'Não diga que a concorrente está enganando. Use sempre "confirme por escrito".'],
  ['geral', 'preço', 'Quanto vou pagar no final do curso?',
    'Abra o simulador financeiro com a mensalidade, a 1ª parcela e o número de parcelas informados e mostre o total estimado, com o reajuste anual. Deixe claro que é uma estimativa e que o contrato vale.',
    'Não prometa percentual de reajuste futuro.'],
  ['geral', 'qualidade', 'EAD vale a mesma coisa que presencial?',
    'O diploma de graduação a distância tem o mesmo valor legal. Mostre o conceito do MEC na aba Diferenciais acadêmicos e lembre que o aluno resolve dúvidas e provas no polo.',
    'Não ofereça graduação como 100% on-line. Semipresencial tem encontros no polo.'],
  ['geral', 'pagamento', 'Não consigo pagar até o vencimento.',
    'Explique a data de vencimento, mostre no boleto o valor e ofereça um lembrete. Pergunte qual dia do mês é melhor para o candidato e verifique as opções disponíveis.',
    'Não prometa desconto de pontualidade: confirme a regra vigente.'],
  ['geral', 'polo', 'Tem polo perto de mim?',
    'Peça o CEP, procure o polo na aba Polos e reputação e confirme se o polo atende o curso e a modalidade antes da matrícula.',
    'É proibido matricular em cidade ou estado sem polo atendido.']
];

let pronto = false;
async function iniciarBanco() {
  if (!pool) return;
  await pool.query(SCHEMA);
  const { rows } = await pool.query('SELECT COUNT(*)::int AS n FROM treinamento_itens');
  if (rows[0].n === 0) {
    for (const s of SEMENTES) {
      await pool.query(
        'INSERT INTO treinamento_itens (concorrente, categoria, pergunta, resposta, cuidado) VALUES ($1,$2,$3,$4,$5)', s);
    }
  }
  pronto = true;
}

function tokenOk(recebido) {
  if (!TOKEN || typeof recebido !== 'string') return false;
  const a = crypto.createHash('sha256').update(recebido).digest();
  const b = crypto.createHash('sha256').update(TOKEN).digest();
  return crypto.timingSafeEqual(a, b);
}

function exigeToken(req, res, next) {
  if (!tokenOk(req.get('x-token'))) return res.status(401).json({ erro: 'Chave de acesso inválida' });
  if (!pool || !pronto) return res.status(503).json({ erro: 'Banco indisponível' });
  next();
}

const texto = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
function lerItem(body) {
  const o = {
    concorrente: texto(body.concorrente, 40) || 'geral',
    categoria: texto(body.categoria, 40) || 'preço',
    pergunta: texto(body.pergunta, 600),
    resposta: texto(body.resposta, 3000),
    cuidado: texto(body.cuidado, 600) || null
  };
  if (!o.pergunta || !o.resposta) return null;
  return o;
}

app.get('/api/health', (req, res) => res.json({ ok: true, banco: pronto }));

app.get('/api/itens', exigeToken, async (req, res) => {
  try {
    const { rows } = await pool.query(`
      SELECT i.*, COALESCE(p.n,0)::int AS praticas, p.media
      FROM treinamento_itens i
      LEFT JOIN (SELECT item_id, COUNT(*) AS n, ROUND(AVG(nota)::numeric,1) AS media
                 FROM treinamento_praticas GROUP BY item_id) p ON p.item_id = i.id
      ORDER BY i.concorrente, i.categoria, i.id`);
    res.json(rows);
  } catch (e) { console.error(e); res.status(500).json({ erro: 'Falha ao listar' }); }
});

app.post('/api/itens', exigeToken, async (req, res) => {
  const o = lerItem(req.body || {});
  if (!o) return res.status(400).json({ erro: 'Pergunta e resposta são obrigatórias' });
  try {
    const { rows } = await pool.query(
      `INSERT INTO treinamento_itens (concorrente, categoria, pergunta, resposta, cuidado)
       VALUES ($1,$2,$3,$4,$5) RETURNING *`, [o.concorrente, o.categoria, o.pergunta, o.resposta, o.cuidado]);
    res.status(201).json(rows[0]);
  } catch (e) { console.error(e); res.status(500).json({ erro: 'Falha ao salvar' }); }
});

app.put('/api/itens/:id', exigeToken, async (req, res) => {
  const id = Number(req.params.id);
  const o = lerItem(req.body || {});
  if (!Number.isInteger(id) || !o) return res.status(400).json({ erro: 'Dados inválidos' });
  try {
    const { rows } = await pool.query(
      `UPDATE treinamento_itens SET concorrente=$1, categoria=$2, pergunta=$3, resposta=$4, cuidado=$5,
       atualizado_em=now() WHERE id=$6 RETURNING *`,
      [o.concorrente, o.categoria, o.pergunta, o.resposta, o.cuidado, id]);
    if (!rows.length) return res.status(404).json({ erro: 'Item não encontrado' });
    res.json(rows[0]);
  } catch (e) { console.error(e); res.status(500).json({ erro: 'Falha ao salvar' }); }
});

app.delete('/api/itens/:id', exigeToken, async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id)) return res.status(400).json({ erro: 'Id inválido' });
  try {
    await pool.query('DELETE FROM treinamento_itens WHERE id=$1', [id]);
    res.status(204).end();
  } catch (e) { console.error(e); res.status(500).json({ erro: 'Falha ao excluir' }); }
});

app.post('/api/praticas', exigeToken, async (req, res) => {
  const b = req.body || {};
  const item = Number(b.item_id), nota = Number(b.nota), consultor = texto(b.consultor, 60);
  if (!Number.isInteger(item) || !Number.isInteger(nota) || nota < 1 || nota > 5 || !consultor)
    return res.status(400).json({ erro: 'Informe item, nota de 1 a 5 e o nome do consultor' });
  try {
    const { rows } = await pool.query(
      'INSERT INTO treinamento_praticas (item_id, consultor, nota) VALUES ($1,$2,$3) RETURNING *', [item, consultor, nota]);
    res.status(201).json(rows[0]);
  } catch (e) {
    if (e.code === '23503') return res.status(404).json({ erro: 'Item não encontrado' });
    console.error(e); res.status(500).json({ erro: 'Falha ao registrar' });
  }
});

app.get('/api/ranking', exigeToken, async (req, res) => {
  try {
    const { rows } = await pool.query(`
      SELECT consultor, COUNT(*)::int AS praticas, ROUND(AVG(nota)::numeric,1) AS media
      FROM treinamento_praticas GROUP BY consultor ORDER BY praticas DESC, media DESC LIMIT 50`);
    res.json(rows);
  } catch (e) { console.error(e); res.status(500).json({ erro: 'Falha ao listar' }); }
});

app.use('/api', (req, res) => res.status(404).json({ erro: 'Rota não encontrada' }));
app.use(express.static(path.join(__dirname, 'public'), { extensions: ['html'], maxAge: '5m' }));
app.use((err, req, res, next) => { // JSON inválido etc.
  if (res.headersSent) return next(err);
  res.status(400).json({ erro: 'Pedido inválido' });
});

app.listen(PORT, () => console.log(`Central no ar na porta ${PORT}`));
iniciarBanco().catch(e => console.error('Falha ao preparar o banco:', e.message));
