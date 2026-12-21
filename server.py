"""Central Bwipo — biblioteca padrão Python. Use HTTPS em rede externa.

V24: rotas /api/ai/* para a Avaliação 03 com IA (OpenAI somente pelo servidor).
V25: /api/config (relógio, prazos, reprovação, modo da devolutiva), /api/results/released e /api/supervisor/release.
Trilha comercial (trilha/, trilha.py): /api/trilha/progresso, /api/trilha/atendimento-ia, /api/supervisor/trilha e /api/supervisor/trilha-release.
Sem OPENAI_API_KEY (ou com AI_PROVIDER=off) a plataforma funciona como antes, em modo offline.
"""
import os, sqlite3, json, hmac, hashlib, secrets, base64, re, datetime, sys, time
from pathlib import Path
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))  # python -I (testes) não põe a pasta do script no caminho
import trilha, central, central_monitor
DB=Path(os.getenv('BWIPO_DB',str(ROOT/'dados'/'resultados.sqlite3')))
AI_DB=Path(os.getenv('BWIPO_AI_DB',str(DB.parent/'ia.sqlite3')))
PASSWORD=os.getenv('SUPERVISOR_PASSWORD','')
TRUST_PROXY=os.getenv('TRUST_PROXY','0')=='1'
# Sites autorizados a exibir a plataforma em quadro (iframe), ex.: ALLOW_FRAME_FROM="https://cockpit.exemplo.com.br".
# Vazio = só o próprio endereço (padrão seguro). "*" = qualquer site (não recomendado).
FRAME_FROM=' '.join(x for x in os.getenv('ALLOW_FRAME_FROM','').replace(',',' ').split() if x=='*' or re.fullmatch(r'https?://[A-Za-z0-9.:-]+',x))
if not PASSWORD: raise SystemExit('Defina SUPERVISOR_PASSWORD antes de iniciar.')
DB.parent.mkdir(parents=True,exist_ok=True); AI_DB.parent.mkdir(parents=True,exist_ok=True)
with sqlite3.connect(DB) as db:
    db.execute('CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY, data TEXT NOT NULL, received TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS feedback_releases (attempt_id TEXT PRIMARY KEY, released_at TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
    trilha.init(db); central.init(db)
    # V25.15 (A3): segredo para assinar as tentativas da Avaliação 03. Pode vir de RESULTS_SECRET; senão é gerado e guardado no banco.
    _row=db.execute("SELECT value FROM settings WHERE key='results_secret'").fetchone()
    if not _row: db.execute("INSERT INTO settings VALUES ('results_secret',?)",(secrets.token_hex(32),)); _row=db.execute("SELECT value FROM settings WHERE key='results_secret'").fetchone()
RESULTS_SECRET=(os.getenv('RESULTS_SECRET','') or _row[0]).encode()
ATTEMPT_MIN_SECONDS=int(os.getenv('AV3_MIN_SECONDS','180')); ATTEMPT_MAX_SECONDS=14*24*3600
def attempt_token(aid): return hmac.new(RESULTS_SECRET,aid.encode(),hashlib.sha256).hexdigest()
def new_attempt():
    aid=f'av3-{int(time.time())}-{secrets.token_hex(8)}'; return {'ok':True,'attemptId':aid,'token':attempt_token(aid)}
def attempt_check(aid,token):
    """V25.25: 'ok' (aberta pela central, assinada e no prazo), 'cedo' (tempo mínimo ainda não atingido) ou 'invalida'."""
    m=re.fullmatch(r'av3-(\d{9,11})-[0-9a-f]{16}',aid if isinstance(aid,str) else '')
    if not m or not isinstance(token,str) or not hmac.compare_digest(token.encode(),attempt_token(aid).encode()): return 'invalida'
    age=time.time()-int(m.group(1))
    if age<ATTEMPT_MIN_SECONDS: return 'cedo'
    return 'ok' if age<=ATTEMPT_MAX_SECONDS else 'invalida'
def attempt_ok(aid,token):
    """Tentativa da Avaliação 03 aberta pela própria central, assinada e entregue num prazo plausível."""
    return attempt_check(aid,token)=='ok'
FUTURE_TOLERANCE_SECONDS=600  # V25.25: completedAt no máximo 10 minutos à frente do relógio do servidor
def _no_constant(x): raise ValueError('NaN/Infinity não são JSON válido')
def loads(b):
    """V25.25: json.loads sem NaN/Infinity (o painel do supervisor não conseguiria ler a lista)."""
    return json.loads(b,parse_constant=_no_constant)
def sim_config():
    """Regras da simulação (relógio, prazos, reprovação, devolutiva). Base: conhecimento/base_conhecimento.json; variáveis de ambiente têm prioridade."""
    try: r=json.loads((ROOT/'conhecimento'/'base_conhecimento.json').read_text(encoding='utf-8')).get('regras_simulacao',{})
    except Exception: r={}
    mode=os.getenv('FEEDBACK_CONSULTOR',r.get('devolutiva_consultor','imediata')).strip().lower()
    try: ratio=float(os.getenv('SIM_MINUTOS_POR_MINUTO_REAL',r.get('minutos_simulados_por_minuto_real',5)))
    except ValueError: ratio=5.0
    return {'feedbackMode':'liberada' if mode.startswith('liber') else 'imediata','clockRatio':max(0.0,min(60.0,ratio)),'times':r.get('tempos_minutos',{}),
            'failPct':r.get('reprovacao_percentual',15),'alwaysFail':r.get('cenarios_sempre_reprovados',[]),'neverFail':r.get('cenarios_nunca_reprovados',[]),'queueGrace':r.get('carencia_fila_minutos',10)}
def released(aid):
    with sqlite3.connect(DB) as db: return db.execute('SELECT 1 FROM feedback_releases WHERE attempt_id=?',(aid,)).fetchone() is not None
try:
    if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
    import ai_service
    AI=ai_service.AIService(AI_DB)
    st=AI.status(); print(f"IA: provedor={st['provider']} modelo={st['model']} base={st['knowledgeVersion']}",flush=True)
except Exception as e:  # a plataforma continua disponível no modo offline
    AI=None; print(f'IA indisponível ({type(e).__name__}: {e}). Avaliação 03 seguirá apenas no modo offline.',file=sys.stderr,flush=True)
PUBLIC={'/':'central/index.html','/index.html':'index.html','/01_conhecimentos_gerais.html':'01_conhecimentos_gerais.html','/02_situacoes_e_filas.html':'02_situacoes_e_filas.html','/03_simulacoes_completas.html':'03_simulacoes_completas.html','/04_gestao_de_filas.html':'04_gestao_de_filas.html','/results.js':'results.js',
        '/trilha':'trilha/index.html','/trilha/':'trilha/index.html','/trilha/index.html':'trilha/index.html','/trilha/app.js':'trilha/app.js','/trilha/data.js':'trilha/data.js','/trilha/products.js':'trilha/products.js',
        '/central':'central/index.html','/central/':'central/index.html','/central/index.html':'central/index.html'}
class Handler(BaseHTTPRequestHandler):
    server_version='Bwipo'; sys_version=''
    def log_message(self, fmt, *args):  # não registra corpo nem cabeçalhos
        sys.stderr.write('%s - %s\n'%(self.address_string(),fmt%args))
    def client_ip(self):
        if TRUST_PROXY:
            fwd=self.headers.get('X-Forwarded-For','').split(',')[0].strip()
            if fwd: return fwd
        return self.client_address[0]
    def reply(self, status, data, content='application/json; charset=utf-8'):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type',content); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','same-origin')
        if FRAME_FROM: self.send_header('Content-Security-Policy',"frame-ancestors 'self' "+FRAME_FROM)
        else: self.send_header('X-Frame-Options','SAMEORIGIN')
        self.end_headers(); self.wfile.write(data)
    def authorized(self):
        try:
            raw=self.headers.get('Authorization',''); supplied=base64.b64decode(raw.split(' ',1)[1],validate=True).decode(); ok=raw.startswith('Basic ') and hmac.compare_digest(supplied.encode(),('supervisor:'+PASSWORD).encode())
        except Exception: ok=False
        if not ok:
            self.send_response(401); self.send_header('WWW-Authenticate','Basic realm="Bwipo Supervisor", charset="UTF-8"'); self.send_header('Cache-Control','no-store'); self.end_headers()
        return ok
    def same_origin_json(self):
        """V25.25 (CSRF): POST do supervisor só com Content-Type application/json e, quando o navegador informa, da mesma origem."""
        ok=self.headers.get('Content-Type','').split(';',1)[0].strip().lower()=='application/json'
        site,origin=self.headers.get('Sec-Fetch-Site'),self.headers.get('Origin')
        if ok and site is not None: ok=site.strip().lower() in ('same-origin','none')
        elif ok and origin is not None:
            hosts={self.headers.get('Host','').strip().lower()}
            if TRUST_PROXY: hosts.add(self.headers.get('X-Forwarded-Host','').split(',')[0].strip().lower())
            try: oh=urlsplit(origin.strip()).netloc.lower()
            except ValueError: oh=''
            ok=bool(oh) and oh in hosts
        if not ok: self.reply(403,{'ok':False,'error':'Pedido recusado: origem ou formato inválido.','code':'origem_invalida'})
        return ok
    def ai(self, method, path, body=b''):
        if AI is None: return self.reply(503 if path!='/api/ai/status' else 200,{'available':False,'provider':'off','ok':False,'error':'IA indisponível neste servidor.','code':'ia_desativada'})
        status,data=AI.handle(method,path,body,self.client_ip()); return self.reply(status,data)
    def central_api(self, method):
        """Central de Inteligência Comercial (central.py): preços privados do CRM e aba Treinamento."""
        try: size=int(self.headers.get('Content-Length','0'))
        except ValueError: size=0
        if size<0 or size>central.MAX_DADOS: return self.reply(413,{'erro':'Tamanho inválido'})
        if method!='GET' and not self.same_origin_json(): return
        out=central.handle(method,self.path.split('?',1)[0],self.headers,self.rfile.read(size) if size else b'',DB,PASSWORD,self.client_ip())
        if out is None: return self.reply(404,{'error':'Não encontrado'})
        return self.reply(*out)
    def do_PUT(self):
        if self.path.startswith('/api/central/'): return self.central_api('PUT')
        self.reply(404,{'error':'Não encontrado'})
    def do_DELETE(self):
        if self.path.startswith('/api/central/'): return self.central_api('DELETE')
        self.reply(404,{'error':'Não encontrado'})
    def do_GET(self):
        path=self.path.split('?',1)[0]
        if path.startswith('/api/central/'): return self.central_api('GET')
        if path.startswith('/api/ai/'): return self.ai('GET',path)
        if path in PUBLIC:
            f=ROOT/PUBLIC[path]; return self.reply(200,f.read_bytes(),'application/javascript; charset=utf-8' if f.suffix=='.js' else 'text/html; charset=utf-8')
        if path in ('/supervisor.html','/api/supervisor/results'):
            if not self.authorized():return
            if path.endswith('.html'):return self.reply(200,(ROOT/'supervisor.html').read_bytes(),'text/html; charset=utf-8')
            with sqlite3.connect(DB) as db:
                rel={x[0] for x in db.execute('SELECT attempt_id FROM feedback_releases')}
                rows=[json.loads(x[0]) for x in db.execute('SELECT data FROM attempts ORDER BY received DESC')]
            for r in rows: r['feedbackReleased']=r.get('attemptId') in rel
            return self.reply(200,rows)
        if path=='/api/supervisor/trilha':
            if not self.authorized():return
            return self.reply(200,trilha.supervisor_list(DB))
        if path=='/api/trilha/atendimento-ia': return self.reply(200,{'ready':trilha.ready(AI)})
        if path=='/api/config': return self.reply(200,sim_config())
        if path=='/api/results/released':
            q=dict(x.split('=',1) for x in (self.path.split('?',1)[1] if '?' in self.path else '').split('&') if '=' in x)
            aid=q.get('attemptId','')
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,200}',aid): return self.reply(400,{'error':'Tentativa inválida'})
            cfg=sim_config(); return self.reply(200,{'mode':cfg['feedbackMode'],'released':cfg['feedbackMode']=='imediata' or released(aid)})
        if path=='/health': return self.reply(200,{'ok':True,'ai':bool(AI and AI.status()['available'])})
        self.reply(404,{'error':'Não encontrado'})
    def do_POST(self):
        path=self.path.split('?',1)[0]
        if path.startswith('/api/central/'): return self.central_api('POST')
        if path.startswith('/api/ai/'):
            try: size=int(self.headers.get('Content-Length','0'))
            except ValueError: size=0
            if not 0<size<=600_000: return self.reply(413,{'ok':False,'error':'Tamanho inválido','code':'tamanho'})
            return self.ai('POST',path,self.rfile.read(size))
        # V25.25 (CSRF): todas as rotas POST do supervisor (com senha) exigem JSON da mesma origem.
        if path in ('/api/supervisor/release','/api/supervisor/import','/api/supervisor/trilha-release') and not self.same_origin_json(): return
        if path=='/api/supervisor/release':
            if not self.authorized():return
            try:
                size=int(self.headers.get('Content-Length','0')); assert 0<size<=10_000
                b=loads(self.rfile.read(size)); assert isinstance(b,dict); aid=b['attemptId']; assert isinstance(aid,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,200}',aid)
            except Exception: return self.reply(400,{'error':'Pedido inválido'})
            with sqlite3.connect(DB) as db:
                if b.get('released',True): db.execute('INSERT OR IGNORE INTO feedback_releases VALUES (?,?)',(aid,datetime.datetime.now(datetime.timezone.utc).isoformat()))
                else: db.execute('DELETE FROM feedback_releases WHERE attempt_id=?',(aid,))
            return self.reply(200,{'ok':True,'released':released(aid)})
        if path=='/api/attempts/start': return self.reply(200,new_attempt())
        if path in ('/api/trilha/progresso','/api/trilha/atendimento-ia','/api/supervisor/trilha-release'):
            if path.startswith('/api/supervisor/') and not self.authorized():return
            try:
                size=int(self.headers.get('Content-Length','0')); assert 0<size<=trilha.MAX_STATE+20_000
                b=loads(self.rfile.read(size)); assert isinstance(b,dict)
            except Exception: return self.reply(400,{'error':'Pedido inválido'})
            try:
                if path=='/api/trilha/progresso': out=trilha.save_progress(DB,b)
                elif path=='/api/supervisor/trilha-release': out=trilha.supervisor_release(DB,b)
                else: out=trilha.reply(AI,b,self.client_ip())
            except (TypeError,ValueError,KeyError,AttributeError,RecursionError):  # V25.25: tipos inesperados no JSON → 400, sem derrubar a conexão
                return self.reply(400,{'error':'Pedido inválido'})
            return self.reply(*out)
        if path not in ('/api/results','/api/supervisor/import'):return self.reply(404,{'error':'Não encontrado'})
        if path.endswith('/import') and not self.authorized():return
        try:
            size=int(self.headers.get('Content-Length','0')); assert 0<size<=12_000_000
            r=loads(self.rfile.read(size)); assert isinstance(r,dict) and isinstance(r.get('result'),dict)
            a=r['assessment']; name=r['name']; aid=r['attemptId']; grade=r['result']['grade']; date=r['completedAt'];
            assert type(a) is int and a in (1,2,3,4) and isinstance(name,str) and 0<len(name.strip())<=100 and isinstance(aid,str) and 0<len(aid)<=200 and type(grade) in (int,float) and 0<=grade<=10
            done=datetime.datetime.fromisoformat(date.replace('Z','+00:00')); r['name']=name.strip()
            if done.tzinfo is None: done=done.replace(tzinfo=datetime.timezone.utc)
        except Exception:return self.reply(400,{'error':'Resultado inválido'})
        # V25.25: data de conclusão no futuro faria um registro forjado ser sempre a "última tentativa" no painel.
        if path=='/api/results' and (done-datetime.datetime.now(datetime.timezone.utc)).total_seconds()>FUTURE_TOLERANCE_SECONDS:
            return self.reply(400,{'ok':False,'error':'Data de conclusão no futuro. Confira o relógio do computador e envie de novo.','code':'data_futura'})
        token=r.pop('attemptToken',None)
        # V25.15 (A3): o envio automático da Avaliação 03 só vale para tentativa aberta pela central.
        # V25.25: vale para TODA Avaliação 03 enviada por /api/results (antes, omitir "source" pulava a checagem) e a origem passa a ser
        # sempre 'simulador-carteira'. AV01, AV02 e AV04 seguem como antes; a importação do supervisor (com senha) continua aceitando o JSON exportado.
        if path=='/api/results' and a==3:
            chk=attempt_check(aid,token)
            if chk=='cedo':
                return self.reply(403,{'ok':False,'error':'A central ainda não pode registrar esta tentativa: o tempo mínimo da simulação não foi atingido. Tente novamente em alguns minutos.','code':'cedo_demais'})
            if chk!='ok':
                return self.reply(403,{'ok':False,'error':'Tentativa não reconhecida pela central. Exporte o JSON e entregue ao supervisor.','code':'tentativa_invalida'})
            r['source']='simulador-carteira'
        with sqlite3.connect(DB) as db:
            cur=db.execute('INSERT OR IGNORE INTO attempts VALUES (?,?,?)',(aid,json.dumps(r,ensure_ascii=False),datetime.datetime.now(datetime.timezone.utc).isoformat()))
        self.reply(200,{'ok':True,'inserted':bool(cur.rowcount)})
if __name__=='__main__':
    port=int(os.getenv('PORT','8080')); print(f'Central Bwipo disponível na porta {port}',flush=True); central_monitor.iniciar_agendador(DB,central._monitor_resumir); ThreadingHTTPServer((os.getenv('HOST','0.0.0.0'),port),Handler).serve_forever()
