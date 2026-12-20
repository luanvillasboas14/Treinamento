"""Central de Inteligência Comercial: API da aba Treinamento (SQLite, só biblioteca padrão).

Rotas (todas em /api/central/):
  GET  status                    público: diz se o código de acesso está definido
  GET  treino/itens              exige código: lista perguntas/objeções com média das práticas
  POST treino/itens              exige senha do supervisor: cria item
  PUT/DELETE treino/itens/<id>   exige senha do supervisor: edita / exclui
  POST treino/praticas           exige código: registra uma prática (nota 1 a 5)
  GET  treino/ranking            exige código: quem mais praticou

Código de acesso dos consultores: variável CENTRAL_CODE (ou, se vazia, AI_ACCESS_CODE).
Sem nenhuma das duas, o Treinamento fica fechado para todos. A página /central e os preços estáticos são públicos.
Senha do supervisor: SUPERVISOR_PASSWORD (a mesma do painel do supervisor).
"""
import hmac, json, os, re, sqlite3, time
from pathlib import Path

MAX_DADOS = 100_000
_falhas = {}  # ip -> [horários das tentativas erradas]; segura força bruta do código

SEMENTES = [
    ('geral', 'preço', 'A outra faculdade me passou um valor menor por mês.',
     'Reconheça e peça a proposta completa: valor por mês depois da promoção, número de parcelas, duração da bolsa e regra de reajuste. Compare pelo custo até a conclusão do curso, usando o simulador, e não só pela primeira parcela.',
     'Não diga que a concorrente está enganando. Use sempre "confirme por escrito".'),
    ('geral', 'preço', 'Quanto vou pagar no final do curso?',
     'Abra o simulador financeiro com a mensalidade, a 1ª parcela e o número de parcelas e mostre o total estimado, com o reajuste anual. Deixe claro que é uma estimativa e que o contrato vale.',
     'Não prometa percentual de reajuste futuro.'),
    ('geral', 'qualidade', 'EAD vale a mesma coisa que presencial?',
     'O diploma de graduação a distância tem o mesmo valor legal. Mostre os indicadores do MEC na aba Diferenciais acadêmicos e lembre que o aluno faz provas e tira dúvidas no polo.',
     'Não apresente semipresencial como 100% on-line: há encontros no polo.'),
    ('geral', 'pagamento', 'Não consigo pagar até o vencimento.',
     'Explique a data de vencimento e pergunte qual dia do mês é melhor para o candidato. Verifique as opções disponíveis e registre a combinação.',
     'Não prometa desconto de pontualidade: confirme a regra vigente.'),
    ('geral', 'polo', 'Tem polo perto de mim?',
     'Peça o CEP, procure o polo na aba Polos e reputação e confirme se o polo atende o curso e a modalidade antes da matrícula.',
     'É proibido matricular em cidade ou estado sem polo atendido.'),
]


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS central_treino_itens (
        id INTEGER PRIMARY KEY AUTOINCREMENT, concorrente TEXT NOT NULL DEFAULT 'geral', categoria TEXT NOT NULL DEFAULT 'preço',
        pergunta TEXT NOT NULL, resposta TEXT NOT NULL, cuidado TEXT,
        criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, atualizado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
    db.execute('''CREATE TABLE IF NOT EXISTS central_treino_praticas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL, consultor TEXT NOT NULL,
        nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5), criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
    db.execute('CREATE INDEX IF NOT EXISTS idx_central_praticas_item ON central_treino_praticas(item_id)')
    if db.execute('SELECT COUNT(*) FROM central_treino_itens').fetchone()[0] == 0:
        db.executemany('INSERT INTO central_treino_itens (concorrente,categoria,pergunta,resposta,cuidado) VALUES (?,?,?,?,?)', SEMENTES)


def _codigo():
    return (os.getenv('CENTRAL_CODE', '') or os.getenv('AI_ACCESS_CODE', '')).strip()


def _igual(a, b):
    return hmac.compare_digest(str(a).encode(), str(b).encode())


def _bloqueado(ip):
    agora = time.time()
    lst = [t for t in _falhas.get(ip, []) if agora - t < 300]
    _falhas[ip] = lst
    return len(lst) >= 10


def _codigo_ok(headers, ip):
    """True se o cabeçalho X-Central-Code bate. Falhas repetidas do mesmo IP são bloqueadas por 5 minutos."""
    cod = _codigo()
    if not cod:
        return False, (503, {'erro': 'Treinamento fechado: defina CENTRAL_CODE no ambiente do servidor.'})
    if _bloqueado(ip):
        return False, (429, {'erro': 'Muitas tentativas. Aguarde alguns minutos.'})
    if not _igual(headers.get('X-Central-Code', ''), cod):
        _falhas.setdefault(ip, []).append(time.time())
        return False, (401, {'erro': 'Código de acesso inválido'})
    return True, None


def _admin_ok(headers, ip, senha):
    if _bloqueado(ip):
        return False, (429, {'erro': 'Muitas tentativas. Aguarde alguns minutos.'})
    if not senha or not _igual(headers.get('X-Central-Admin', ''), senha):
        _falhas.setdefault(ip, []).append(time.time())
        return False, (401, {'erro': 'Senha do supervisor inválida'})
    return True, None


def _txt(v, mx):
    return v.strip()[:mx] if isinstance(v, str) else ''


def _item(b):
    if not isinstance(b, dict):
        return None
    o = (_txt(b.get('concorrente'), 40) or 'geral', _txt(b.get('categoria'), 40) or 'preço',
         _txt(b.get('pergunta'), 600), _txt(b.get('resposta'), 3000), _txt(b.get('cuidado'), 600) or None)
    return o if o[2] and o[3] else None


def _rows(cur):
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def handle(method, path, headers, body, db_path, senha_supervisor, ip):
    """Devolve (status, dados) ou None se a rota não for da Central. `dados` pode ser bytes (JSON já pronto)."""
    if not path.startswith('/api/central/'):
        return None
    rota = path[len('/api/central/'):].strip('/')
    if rota == 'status' and method == 'GET':
        return 200, {'codigoDefinido': bool(_codigo())}

    if not rota.startswith('treino/'):
        return 404, {'erro': 'Rota não encontrada'}
    sub = rota[len('treino/'):]

    # práticas e leitura: código dos consultores; criar/editar/excluir itens: senha do supervisor
    escreve_item = sub.startswith('itens') and method in ('POST', 'PUT', 'DELETE')
    ok, err = _admin_ok(headers, ip, senha_supervisor) if escreve_item else _codigo_ok(headers, ip)
    if not ok:
        return err
    with sqlite3.connect(db_path) as db:
        if sub == 'itens' and method == 'GET':
            cur = db.execute('''SELECT i.id,i.concorrente,i.categoria,i.pergunta,i.resposta,i.cuidado,
                COALESCE(p.n,0) AS praticas, p.media FROM central_treino_itens i
                LEFT JOIN (SELECT item_id, COUNT(*) n, ROUND(AVG(nota),1) media FROM central_treino_praticas GROUP BY item_id) p ON p.item_id=i.id
                ORDER BY i.concorrente, i.categoria, i.id''')
            return 200, _rows(cur)
        if sub == 'itens' and method == 'POST':
            try:
                o = _item(json.loads(body))
            except ValueError:
                o = None
            if not o:
                return 400, {'erro': 'Pergunta e resposta são obrigatórias'}
            cur = db.execute('INSERT INTO central_treino_itens (concorrente,categoria,pergunta,resposta,cuidado) VALUES (?,?,?,?,?)', o)
            return 201, {'id': cur.lastrowid}
        m = re.fullmatch(r'itens/(\d{1,9})', sub)
        if m and method == 'PUT':
            try:
                o = _item(json.loads(body))
            except ValueError:
                o = None
            if not o:
                return 400, {'erro': 'Dados inválidos'}
            cur = db.execute("UPDATE central_treino_itens SET concorrente=?,categoria=?,pergunta=?,resposta=?,cuidado=?,atualizado_em=CURRENT_TIMESTAMP WHERE id=?", o + (int(m.group(1)),))
            return (200, {'ok': True}) if cur.rowcount else (404, {'erro': 'Item não encontrado'})
        if m and method == 'DELETE':
            db.execute('DELETE FROM central_treino_praticas WHERE item_id=?', (int(m.group(1)),))
            db.execute('DELETE FROM central_treino_itens WHERE id=?', (int(m.group(1)),))
            return 200, {'ok': True}
        if sub == 'praticas' and method == 'POST':
            try:
                b = json.loads(body)
                item, nota, nome = int(b['item_id']), int(b['nota']), _txt(b.get('consultor'), 60)
                assert 1 <= nota <= 5 and nome
            except Exception:
                return 400, {'erro': 'Informe item, nota de 1 a 5 e o nome do consultor'}
            if not db.execute('SELECT 1 FROM central_treino_itens WHERE id=?', (item,)).fetchone():
                return 404, {'erro': 'Item não encontrado'}
            db.execute('INSERT INTO central_treino_praticas (item_id,consultor,nota) VALUES (?,?,?)', (item, nome, nota))
            return 201, {'ok': True}
        if sub == 'ranking' and method == 'GET':
            cur = db.execute('SELECT consultor, COUNT(*) AS praticas, ROUND(AVG(nota),1) AS media FROM central_treino_praticas GROUP BY consultor ORDER BY praticas DESC, media DESC LIMIT 50')
            return 200, _rows(cur)
    return 404, {'erro': 'Rota não encontrada'}
