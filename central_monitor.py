"""Central: monitor de preços das concorrentes (só biblioteca padrão).

Uma vez por semana (ou quando o supervisor pedir) abre uma lista FIXA de páginas públicas (central/monitor_urls.json),
guarda as linhas que mostram preço (texto com "R$") e avisa quando alguma mudou. Se a IA estiver ligada, ela resume a mudança
em um texto curto para o time comercial.

Cuidados: só acessa as URLs da lista (não aceita endereço vindo do navegador), respeita o robots.txt, identifica-se com um
nome genérico, faz 1 pedido por página, limita o tamanho da resposta e não segue redirecionamento para outro domínio.
Muitos sites mostram o preço só por JavaScript ou em simulador: nesses casos a página aparece como "sem preço no HTML" e não gera alerta.

A verificação semanal automática vem LIGADA; para desligar use CENTRAL_MONITOR=0 (CENTRAL_MONITOR_DIAS=7 por padrão)."""
import hashlib, json, os, re, sqlite3, sys, threading, time
import urllib.request, urllib.error, urllib.parse, urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URLS_PATH = ROOT / 'central' / 'monitor_urls.json'
UA = 'Mozilla/5.0 (compatible; MonitorPrecosCentral/1.0)'
MAX_BYTES = 1_500_000
MAX_LINHAS = 60
_trava = threading.Lock()
_estado = {'executando': False, 'inicio': None}


def urls():
    try:
        dados = json.loads(URLS_PATH.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [u for u in dados if isinstance(u, dict) and str(u.get('url', '')).startswith('https://')]


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS central_monitor_paginas (
        url TEXT PRIMARY KEY, instituicao TEXT, nome TEXT, verificado_em TEXT, status TEXT, linhas TEXT NOT NULL DEFAULT '[]')''')
    db.execute('''CREATE TABLE IF NOT EXISTS central_monitor_alertas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, criado_em TEXT NOT NULL, instituicao TEXT, nome TEXT, url TEXT,
        removidas TEXT NOT NULL, adicionadas TEXT NOT NULL, resumo TEXT)''')


class _Texto(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pular = 0
        self.partes = []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript', 'template'):
            self.pular += 1
        elif tag in ('p', 'div', 'li', 'tr', 'td', 'br', 'h1', 'h2', 'h3', 'h4', 'section', 'span'):
            self.partes.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript', 'template') and self.pular:
            self.pular -= 1

    def handle_data(self, d):
        if not self.pular:
            self.partes.append(d)


def linhas_com_preco(html):
    """Linhas de texto visíveis que contêm preço em reais, sem repetições, na ordem em que aparecem."""
    p = _Texto()
    try:
        p.feed(html)
    except Exception:
        pass
    vistas, saida = set(), []
    for bruto in ''.join(p.partes).split('\n'):
        linha = re.sub(r'\s+', ' ', bruto).strip()
        if 'R$' in linha and re.search(r'R\$\s*\d', linha) and 3 <= len(linha) <= 240 and linha not in vistas:
            vistas.add(linha)
            saida.append(linha)
        if len(saida) >= MAX_LINHAS:
            break
    return saida


def _robots_permite(url, abrir):
    partes = urllib.parse.urlsplit(url)
    try:
        corpo = abrir(partes.scheme + '://' + partes.netloc + '/robots.txt')
    except urllib.error.HTTPError as e:
        return e.code < 500           # 4xx = sem restrições; 5xx = não acessar
    except Exception:
        return True
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(corpo.decode('utf-8', 'replace').splitlines())
    return rp.can_fetch(UA, url)


def _abrir(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html,*/*;q=0.5', 'Accept-Language': 'pt-BR,pt;q=0.9'})
    host = urllib.parse.urlsplit(url).hostname or ''
    with urllib.request.urlopen(req, timeout=20) as r:
        final = urllib.parse.urlsplit(r.geturl()).hostname or ''
        if final.removeprefix('www.') != host.removeprefix('www.'):
            raise ValueError('redirecionou para outro domínio')
        return r.read(MAX_BYTES)


def _agora():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def _diff(antes, depois):
    return [x for x in antes if x not in depois], [x for x in depois if x not in antes]


def _resumo_simples(nome, rem, add):
    return '%s: %d linha(s) de preço mudaram. Antes: %s. Agora: %s.' % (
        nome, len(rem) + len(add), ' | '.join(rem[:3]) or '—', ' | '.join(add[:3]) or '—')


def verificar(db_path, resumir=None, abrir=None, lista=None, pausa=1.0):
    """Verifica todas as páginas. `resumir(nome, removidas, adicionadas)` devolve um texto curto (IA) ou None.
    Devolve um resumo da execução. Só roda uma verificação por vez."""
    if not _trava.acquire(blocking=False):
        return {'ja_executando': True}
    abrir = abrir or _abrir
    _estado.update(executando=True, inicio=_agora())
    res = {'paginas': 0, 'com_preco': 0, 'sem_preco': 0, 'bloqueadas': 0, 'erros': 0, 'alertas': 0, 'primeira_leitura': 0}
    try:
        with sqlite3.connect(db_path) as db:
            init(db)
            for item in (lista if lista is not None else urls()):
                url, nome, inst = item['url'], item.get('nome') or item['url'], item.get('instituicao') or ''
                res['paginas'] += 1
                antes_row = db.execute('SELECT linhas FROM central_monitor_paginas WHERE url=?', (url,)).fetchone()
                antes = json.loads(antes_row[0]) if antes_row else None
                status, linhas = 'ok', []
                try:
                    if not _robots_permite(url, abrir):
                        status = 'bloqueada_robots'
                    else:
                        linhas = linhas_com_preco(abrir(url).decode('utf-8', 'replace'))
                        status = 'ok' if linhas else 'sem_preco_no_html'
                except Exception as e:
                    status = 'erro'
                    print('Monitor: falha em %s (%s)' % (url, type(e).__name__), file=sys.stderr, flush=True)
                res['bloqueadas' if status == 'bloqueada_robots' else 'erros' if status == 'erro' else 'sem_preco' if status == 'sem_preco_no_html' else 'com_preco'] += 1
                if status == 'ok':
                    if antes is None:
                        res['primeira_leitura'] += 1
                    elif antes:
                        rem, add = _diff(antes, linhas)
                        if rem or add:
                            txt = None
                            if resumir:
                                try:
                                    txt = resumir(nome, rem[:12], add[:12])
                                except Exception:
                                    txt = None
                            db.execute('INSERT INTO central_monitor_alertas (criado_em,instituicao,nome,url,removidas,adicionadas,resumo) VALUES (?,?,?,?,?,?,?)',
                                       (_agora(), inst, nome, url, json.dumps(rem[:12], ensure_ascii=False), json.dumps(add[:12], ensure_ascii=False),
                                        (txt or _resumo_simples(nome, rem, add))[:1200]))
                            res['alertas'] += 1
                    db.execute('INSERT INTO central_monitor_paginas (url,instituicao,nome,verificado_em,status,linhas) VALUES (?,?,?,?,?,?) '
                               'ON CONFLICT(url) DO UPDATE SET instituicao=excluded.instituicao,nome=excluded.nome,verificado_em=excluded.verificado_em,status=excluded.status,linhas=excluded.linhas',
                               (url, inst, nome, _agora(), status, json.dumps(linhas, ensure_ascii=False)))
                else:   # guarda o status, mas mantém as linhas da última leitura boa
                    db.execute('INSERT INTO central_monitor_paginas (url,instituicao,nome,verificado_em,status,linhas) VALUES (?,?,?,?,?,?) '
                               'ON CONFLICT(url) DO UPDATE SET verificado_em=excluded.verificado_em,status=excluded.status',
                               (url, inst, nome, _agora(), status, json.dumps(antes or [], ensure_ascii=False)))
                db.commit()
                if pausa:
                    time.sleep(pausa)
            db.execute("INSERT INTO settings (key,value) VALUES ('central_monitor_ultima',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (_agora(),))
        return res
    finally:
        _estado['executando'] = False
        _trava.release()


def painel(db_path):
    with sqlite3.connect(db_path) as db:
        init(db)
        paginas = db.execute('SELECT instituicao,nome,verificado_em,status FROM central_monitor_paginas ORDER BY instituicao,nome').fetchall()
        alertas = db.execute('SELECT id,criado_em,instituicao,nome,url,removidas,adicionadas,resumo FROM central_monitor_alertas ORDER BY id DESC LIMIT 20').fetchall()
        ult = db.execute("SELECT value FROM settings WHERE key='central_monitor_ultima'").fetchone()
    return {
        'executando': _estado['executando'], 'ultima_verificacao': ult[0] if ult else None, 'paginas_na_lista': len(urls()),
        'paginas': [{'instituicao': a, 'nome': b, 'verificado_em': c, 'status': d} for a, b, c, d in paginas],
        'alertas': [{'id': a, 'criado_em': b, 'instituicao': c, 'nome': d, 'url': e, 'removidas': json.loads(f), 'adicionadas': json.loads(g), 'resumo': h}
                    for a, b, c, d, e, f, g, h in alertas]}


def iniciar_agendador(db_path, resumir=None):
    """Thread que verifica a cada CENTRAL_MONITOR_DIAS (padrão 7) dias. Vem ligada; CENTRAL_MONITOR=0 desliga."""
    if os.getenv('CENTRAL_MONITOR', '1') == '0':
        return None
    try:
        dias = max(1, int(os.getenv('CENTRAL_MONITOR_DIAS', '7')))
    except ValueError:
        dias = 7

    def laco():
        while True:
            try:
                with sqlite3.connect(db_path) as db:
                    init(db)
                    ult = db.execute("SELECT value FROM settings WHERE key='central_monitor_ultima'").fetchone()
                vencido = True
                if ult:
                    import calendar
                    vencido = time.time() - calendar.timegm(time.strptime(ult[0], '%Y-%m-%dT%H:%M:%SZ')) > dias * 86400
                if vencido:
                    verificar(db_path, resumir)
            except Exception as e:
                print('Monitor: erro no agendador (%s)' % type(e).__name__, file=sys.stderr, flush=True)
            time.sleep(3600)
    t = threading.Thread(target=laco, name='central-monitor', daemon=True)
    t.start()
    return t
