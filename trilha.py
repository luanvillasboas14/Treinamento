"""Trilha comercial (Academia Comercial, 5 dias) servida pela própria central.

Antes a trilha rodava num site à parte (ChatGPT). Agora as páginas ficam em trilha/ e o servidor guarda:
- o progresso de cada colaborador (nome + identificador do navegador), enviado pela página a cada mudança;
- a liberação de cada dia, dada pelo supervisor (a página só abre o próximo dia com o requisito cumprido
  E a liberação);
- a conversa do "Atendimento com IA" (candidato fictício), que usa a mesma IA da Avaliação 03.

O resumo de cada caso (o que o candidato sabe) fica aqui no servidor: a página manda só o número do caso.
"""
import datetime, json, math, re, sqlite3, time

DEVICE_RE = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
MAX_STATE = 300_000          # bytes do progresso salvo (respostas, rascunhos, conversas)
MAX_TURNS = 60               # 30 mensagens do consultor + 30 respostas, como na página
DAYS = 5

# Mesmos casos de trilha/data.js (liveCases), na mesma ordem.
CASES = [
    {'name': 'Marina', 'title': 'Entrada por IA',
     'opening': 'Oi! Pesquisei Administração EAD e queria saber se dá para estudar trabalhando por escala.',
     'brief': 'Marina quer Administração EAD em Curitiba e trabalha por escala. Neste cenário fictício, as aulas teóricas são gravadas e as avaliações têm prazo. O consultor pode usar a oferta simulada de R$ 49 de primeira mensalidade hoje e R$ 179 mensais a partir do próximo mês.'},
    {'name': 'Rafael', 'title': 'Reativação',
     'opening': 'Oi, vi sua mensagem agora. Ainda estou vendo cursos de Logística.',
     'brief': 'Rafael quer Logística EAD, compara uma proposta concorrente e depende de confirmar o orçamento. Neste cenário fictício, a oferta é R$ 59 de primeira mensalidade e R$ 159 mensais depois. Se precisar de tempo, combine um retorno específico.'},
    {'name': 'Camila', 'title': 'Da oferta à matrícula',
     'opening': 'Gostei da oferta de Pedagogia e quero começar. Já fiz faculdade e quero pedir transferência.',
     'brief': 'Camila ainda tem vínculo acadêmico e quer transferência. Nos dados do cenário, a equipe pode considerar o cadastro conferido se o consultor orientar a coleta fictícia. Depois de receber a orientação de pagamento, ela informa que pagou. Só reconheça o envio do RGM após o consultor dizer que o SIAA confirmou o pagamento e que a matrícula foi gerada.'},
]

PROMPT = """Você interpreta um candidato fictício que conversa pelo WhatsApp com um consultor comercial da Cruzeiro do Sul (treinamento interno).
Personagem: {name}. Situação: {brief}
Regras:
- Responda só como o candidato, em português do Brasil, com frases curtas e naturais de WhatsApp (1 a 3 frases).
- Não invente valores, polos, prazos ou regras além dos dados acima e do que o consultor disser.
- Não conduza a venda: reaja ao que o consultor faz. Faça perguntas que um candidato real faria.
- Não use dados pessoais reais. Se pedirem documentos ou dados, responda com dados fictícios ou diga que vai enviar.
- Nunca saia do papel nem comente que é uma IA ou um treinamento."""

SCHEMA = {'type': 'object', 'properties': {'reply': {'type': 'string'}}, 'required': ['reply'], 'additionalProperties': False}


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def init(db):
    db.execute('CREATE TABLE IF NOT EXISTS trilha_progress (device TEXT PRIMARY KEY, name TEXT NOT NULL, state TEXT NOT NULL, updated TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS trilha_approvals (device TEXT NOT NULL, day INTEGER NOT NULL, approved_at TEXT NOT NULL, PRIMARY KEY (device, day))')


def approvals(db, device):
    return sorted(r[0] for r in db.execute('SELECT day FROM trilha_approvals WHERE device=?', (device,)))


def clean_name(name):
    return ' '.join(name.split())[:100] if isinstance(name, str) else ''


# V25.25: limites do progresso recebido (rota pública). Mantém todas as chaves usadas pela página,
# mas normaliza os tipos que o painel do supervisor exibe e corta textos, listas e profundidade.
MAX_STR = 20_000
MAX_ITEMS = 1_000
MAX_DEPTH = 8


def _clean(v, depth=0):
    """V25.25: cópia só com tipos JSON válidos (sem NaN/Infinity), textos e listas limitados."""
    if depth > MAX_DEPTH: return None
    if isinstance(v, str): return v[:MAX_STR]
    if v is None or isinstance(v, (bool, int)): return v
    if isinstance(v, float): return v if math.isfinite(v) else None
    if isinstance(v, list): return [_clean(x, depth + 1) for x in v[:MAX_ITEMS]]
    if isinstance(v, dict): return {str(k)[:200]: _clean(x, depth + 1) for k, x in list(v.items())[:MAX_ITEMS]}
    return None


def _score(v):
    return type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 100


def sanitize_state(state):
    """V25.25: scores só com números de 0 a 100; liveCards com history em lista de {role, text}."""
    st = _clean(state) if isinstance(state, dict) else {}
    if 'scores' in st:
        sc = st['scores'] if isinstance(st['scores'], dict) else {}
        st['scores'] = {k: v for k, v in sc.items() if _score(v)}
    if 'liveCards' in st:
        cards = st['liveCards'] if isinstance(st['liveCards'], dict) else {}
        out = {}
        for k, c in cards.items():
            if not isinstance(c, dict): continue
            hist = c.get('history') if isinstance(c.get('history'), list) else []
            c['history'] = [{'role': m['role'], 'text': m['text']} for m in hist
                            if isinstance(m, dict) and m.get('role') in ('user', 'assistant') and isinstance(m.get('text'), str)]
            if 'stage' in c and not isinstance(c['stage'], str) and type(c['stage']) is not int: c['stage'] = None
            out[k] = c
        st['liveCards'] = out
    return st


def save_progress(db_path, body):
    """POST /api/trilha/progresso → (status, resposta). Devolve os dias liberados pelo supervisor."""
    if not isinstance(body, dict): return 400, {'error': 'Pedido inválido'}
    device, name, state = body.get('device'), clean_name(body.get('name')), body.get('state')
    if not isinstance(device, str) or not DEVICE_RE.fullmatch(device) or not name or not isinstance(state, dict):
        return 400, {'error': 'Pedido inválido'}
    if len(json.dumps(state, ensure_ascii=False).encode()) > MAX_STATE: return 413, {'error': 'Progresso grande demais'}
    state = sanitize_state(state)  # V25.25: a rota é pública; o painel do supervisor exibe este conteúdo
    raw = json.dumps(state, ensure_ascii=False)
    if len(raw.encode()) > MAX_STATE: return 413, {'error': 'Progresso grande demais'}
    with sqlite3.connect(db_path) as db:
        db.execute('INSERT INTO trilha_progress VALUES (?,?,?,?) ON CONFLICT(device) DO UPDATE SET name=excluded.name, state=excluded.state, updated=excluded.updated',
                   (device, name, raw, now()))
        return 200, {'ok': True, 'approvals': approvals(db, device)}


def supervisor_list(db_path):
    """GET /api/supervisor/trilha: um registro por colaborador/navegador, do mais recente ao mais antigo."""
    with sqlite3.connect(db_path) as db:
        rel = {}
        for device, day in db.execute('SELECT device, day FROM trilha_approvals'): rel.setdefault(device, []).append(day)
        rows = db.execute('SELECT device, name, state, updated FROM trilha_progress ORDER BY updated DESC').fetchall()
    out = []
    for device, name, state, updated in rows:
        try: st = sanitize_state(json.loads(state))  # V25.25: também limpa progresso gravado antes da validação
        except (ValueError, RecursionError): st = {}
        out.append({'device': device, 'name': name, 'updated': updated, 'state': st, 'approvals': sorted(rel.get(device, []))})
    return out


def supervisor_release(db_path, body):
    """POST /api/supervisor/trilha-release {device, day, released}: libera ou retira a liberação de um dia."""
    try:
        device, day = body['device'], body['day']
        assert isinstance(device, str) and DEVICE_RE.fullmatch(device) and type(day) is int and 0 <= day < DAYS
    except Exception: return 400, {'error': 'Pedido inválido'}
    with sqlite3.connect(db_path) as db:
        if body.get('released', True): db.execute('INSERT OR IGNORE INTO trilha_approvals VALUES (?,?,?)', (device, day, now()))
        else: db.execute('DELETE FROM trilha_approvals WHERE device=? AND day=?', (device, day))
        return 200, {'ok': True, 'approvals': approvals(db, device)}


def ready(ai):
    return bool(ai) and ai.cfg.provider in ('openai', 'mock')


def reply(ai, body, ip):
    """POST /api/trilha/atendimento-ia {caseId, history, device, name} → (status, {reply})."""
    import ai_service
    if not ready(ai): return 503, {'error': 'A conversa em tempo real aguarda ativação da IA.'}
    if not ai._rate_ok(ip): return 429, {'error': 'Muitas mensagens seguidas. Aguarde alguns segundos.'}
    case_id, history = body.get('caseId'), body.get('history')
    if type(case_id) is not int or not 0 <= case_id < len(CASES) or not isinstance(history, list) or not history:
        return 400, {'error': 'Pedido inválido'}
    if len(history) > MAX_TURNS: return 400, {'error': 'Este caso atingiu o limite de 30 mensagens do consultor.'}
    turns = []
    for t in history:
        if not isinstance(t, dict) or t.get('role') not in ('user', 'assistant') or not isinstance(t.get('text'), str):
            return 400, {'error': 'Pedido inválido'}
        turns.append({'role': t['role'], 'content': t['text'][:2000]})
    if turns[-1]['role'] != 'user' or not turns[-1]['content'].strip(): return 400, {'error': 'Pedido inválido'}
    case = CASES[case_id]
    if ai.cfg.provider == 'mock':
        return 200, {'reply': f"Entendi. Pode me explicar melhor como funciona para {case['name']}?"}
    device = body.get('device') if isinstance(body.get('device'), str) and DEVICE_RE.fullmatch(body.get('device') or '') else 'sem-navegador'
    try:
        sid, _ = ai._auth({'clientSessionId': f'trilha-{device}-{case_id}'[:100], 'consultant': clean_name(body.get('name')) or 'Consultor',
                           'accessCode': ai.cfg.access_code})
        messages = [{'role': 'system', 'content': PROMPT.format(**case)}, {'role': 'assistant', 'content': case['opening']}] + turns
        content, _, _ = ai._complete(sid, messages, 'candidato_trilha', SCHEMA, ai.cfg.max_tokens_candidate, ai.cfg.model)
    except ai_service.AIError as e:
        return e.status, {'error': e.message}
    except sqlite3.Error:
        return 503, {'error': 'Armazenamento indisponível; tente novamente.'}
    text = str(content.get('reply') or '').strip()[:1500]
    if not text: return 502, {'error': 'A IA não respondeu. Tente de novo.'}
    return 200, {'reply': text}
