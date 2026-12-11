"""V25.25: segurança e robustez do servidor (AV3 com token, data futura, trilha sanitizada, CSRF, JSON malformado)."""
import base64
import datetime
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import trilha  # noqa: E402

SUP = (ROOT / 'supervisor.html').read_text(encoding='utf-8')
AUTH = 'Basic ' + base64.b64encode(b'supervisor:senha-supervisor-teste').decode()
DEVICE = '12345678-1234-1234-1234-123456789abc'


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


def start_server(tmp, port, min_seconds):
    env = dict(os.environ, SUPERVISOR_PASSWORD='senha-supervisor-teste', AI_PROVIDER='mock', PORT=str(port), HOST='127.0.0.1',
               BWIPO_DB=str(Path(tmp) / 'r.sqlite3'), AV3_MIN_SECONDS=str(min_seconds))
    for k in ('OPENAI_API_KEY', 'RESULTS_SECRET', 'TRUST_PROXY'): env.pop(k, None)
    proc = subprocess.Popen([sys.executable, '-I', str(ROOT / 'server.py')], env=env, cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try: urllib.request.urlopen('http://127.0.0.1:%d/health' % port, timeout=1); break
        except Exception: time.sleep(0.1)
    return proc


class Base(unittest.TestCase):
    MIN_SECONDS = 0

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(); cls.port = free_port()
        cls.proc = start_server(cls.tmp, cls.port, cls.MIN_SECONDS)

    @classmethod
    def tearDownClass(cls): cls.proc.terminate(); cls.proc.wait(5)

    def req(self, path, body=None, auth=False, headers=None, raw=None, method='POST'):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else b'')
        h = {'Content-Type': 'application/json'}; h.update(headers or {})
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path), data=data if method == 'POST' else None, method=method, headers=h)
        if auth: r.add_header('Authorization', AUTH)
        try:
            with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b'null')
        except urllib.error.HTTPError as e:
            body = e.read()
            try: return e.code, json.loads(body or b'null')
            except ValueError: return e.code, None

    def result(self, aid, a=3, source='simulador-carteira', token=None, completed='2026-12-04T12:00:00Z'):
        r = {'assessment': a, 'name': 'Pessoa Teste', 'attemptId': aid, 'completedAt': completed, 'result': {'grade': 7}}
        if source is not None: r['source'] = source
        if token: r['attemptToken'] = token
        return r


class ResultadosAv3(Base):
    def test_av3_sem_source_e_sem_token_rejeitada(self):
        st, out = self.req('/api/results', self.result('av3-forjada-1', source=None))
        self.assertEqual(st, 403); self.assertEqual(out['code'], 'tentativa_invalida')
        st, out = self.req('/api/results', self.result('av3-forjada-2', source='outra-coisa'))
        self.assertEqual(st, 403)

    def test_av3_com_token_valido_vira_simulador_carteira(self):
        st, t = self.req('/api/attempts/start')
        st, out = self.req('/api/results', self.result(t['attemptId'], source=None, token=t['token']))
        self.assertEqual((st, out['inserted']), (200, True))
        st, rows = self.req('/api/supervisor/results', auth=True, method='GET')
        row = next(x for x in rows if x['attemptId'] == t['attemptId'])
        self.assertEqual(row['source'], 'simulador-carteira'); self.assertNotIn('attemptToken', row)

    def test_av1_av2_av4_seguem_aceitas(self):
        for a in (1, 2, 4):
            self.assertEqual(self.req('/api/results', self.result(f'v2525-av{a}', a=a, source=None))[0], 200)

    def test_importacao_com_senha_segue_aceita(self):
        st, out = self.req('/api/supervisor/import', self.result('av3-carteira-legado-v2525'), auth=True)
        self.assertEqual((st, out['inserted']), (200, True))
        # sem senha continua 401
        self.assertEqual(self.req('/api/supervisor/import', self.result('av3-carteira-legado-x'))[0], 401)

    def test_data_futura_rejeitada(self):
        futuro = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=365)).isoformat()
        st, out = self.req('/api/results', self.result('v2525-futuro', a=1, completed=futuro))
        self.assertEqual(st, 400); self.assertEqual(out['code'], 'data_futura')
        quase = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=2)).isoformat()
        self.assertEqual(self.req('/api/results', self.result('v2525-quase', a=1, completed=quase))[0], 200)

    def test_json_malformado_devolve_400(self):
        for raw in (b'[1,2]', b'"x"', b'{"assessment":1,"result":[1]}', b'{"assessment":1,"name":"A","attemptId":"z","completedAt":5,"result":{"grade":5}}',
                    b'{"assessment":1,"name":"A","attemptId":"z","completedAt":"2026-01-01","result":{"grade":NaN}}', b'\xff\xfe'):
            self.assertEqual(self.req('/api/results', raw=raw)[0], 400, raw)
        self.assertEqual(self.req('/api/supervisor/release', raw=b'[1]', auth=True)[0], 400)
        self.assertEqual(self.req('/api/supervisor/trilha-release', raw=b'{"device":[],"day":1}', auth=True)[0], 400)
        self.assertEqual(self.req('/api/trilha/progresso', raw=b'{"device":1,"name":{},"state":[]}')[0], 400)
        self.assertEqual(self.req('/api/trilha/progresso', {'device': DEVICE, 'name': 'A', 'state': {'x': float('nan')}})[0], 400)


class Av3CedoDemais(Base):
    MIN_SECONDS = 3600

    def test_codigo_cedo_demais(self):
        st, t = self.req('/api/attempts/start')
        st, out = self.req('/api/results', self.result(t['attemptId'], token=t['token']))
        self.assertEqual(st, 403); self.assertEqual(out['code'], 'cedo_demais'); self.assertIn('Tente novamente em alguns minutos', out['error'])


class Csrf(Base):
    def test_origem_e_formato(self):
        body = {'attemptId': 'av3-x-1', 'released': True}
        st, out = self.req('/api/supervisor/release', body, auth=True, headers={'Origin': 'https://evil.example'})
        self.assertEqual((st, out['code']), (403, 'origem_invalida'))
        self.assertEqual(self.req('/api/supervisor/release', body, auth=True, headers={'Sec-Fetch-Site': 'cross-site'})[0], 403)
        self.assertEqual(self.req('/api/supervisor/release', body, auth=True, headers={'Content-Type': 'text/plain'})[0], 403)
        self.assertEqual(self.req('/api/supervisor/import', self.result('av3-csrf', a=1), auth=True, headers={'Content-Type': 'application/x-www-form-urlencoded'})[0], 403)
        self.assertEqual(self.req('/api/supervisor/trilha-release', {'device': DEVICE, 'day': 0}, auth=True, headers={'Origin': 'null'})[0], 403)
        # mesma origem continua funcionando
        same = {'Origin': 'http://127.0.0.1:%d' % self.port}
        self.assertEqual(self.req('/api/supervisor/release', body, auth=True, headers=same)[0], 200)
        self.assertEqual(self.req('/api/supervisor/trilha-release', {'device': DEVICE, 'day': 0}, auth=True, headers={'Sec-Fetch-Site': 'same-origin'})[0], 200)
        self.assertEqual(self.req('/api/supervisor/import', self.result('av1-csrf-ok', a=1), auth=True, headers={'Content-Type': 'application/json; charset=utf-8'})[0], 200)

    def test_fetch_do_supervisor_envia_json(self):
        for rota in ('/api/supervisor/release', '/api/supervisor/import', '/api/supervisor/trilha-release'):
            self.assertIn(f"fetch('{rota}',{{method:'POST',headers:{{'Content-Type':'application/json'}}", SUP)


class TrilhaSanitizada(Base):
    def test_score_malicioso_descartado(self):
        state = {'scores': {'0': '<img src=x onerror=alert(1)>', '1': 85, '2': 150, '3': True, '4': 0},
                 'liveCards': {'0': {'stage': {'x': 1}, 'history': 'nao-e-lista'},
                               '1': {'stage': 'abertura', 'history': [{'role': 'user', 'text': 'oi'}, {'role': '<b>', 'text': 'x'}, 'lixo', None]},
                               '2': 'lixo'},
                 'practiceDrafts': {'0': 'a' * 50_000}, 'practice': {'0': True}}
        st, out = self.req('/api/trilha/progresso', {'device': DEVICE, 'name': 'Colab', 'state': state})
        self.assertEqual(st, 200)
        st, rows = self.req('/api/supervisor/trilha', auth=True, method='GET')
        s = next(r for r in rows if r['device'] == DEVICE)['state']
        self.assertEqual(s['scores'], {'1': 85, '4': 0})
        self.assertEqual(s['liveCards']['0'], {'stage': None, 'history': []})
        self.assertEqual(s['liveCards']['1']['history'], [{'role': 'user', 'text': 'oi'}])
        self.assertNotIn('2', s['liveCards'])
        self.assertEqual(len(s['practiceDrafts']['0']), trilha.MAX_STR)
        self.assertEqual(s['practice'], {'0': True})

    def test_unitario_sanitize(self):
        self.assertEqual(trilha.sanitize_state({'scores': 'x'})['scores'], {})
        self.assertEqual(trilha.sanitize_state({'liveCards': []})['liveCards'], {})
        self.assertEqual(trilha.sanitize_state({'a': float('inf'), 'quizRevision': 3}), {'a': None, 'quizRevision': 3})

    def test_painel_escapa_dados_da_trilha(self):
        self.assertNotIn("scores[id]+'%'", SUP)
        self.assertIn('tPct(scores[id])', SUP)
        self.assertIn('Array.isArray(c.history)', SUP)
        self.assertIn('${tEsc(date(r.updated))}', SUP)


if __name__ == '__main__':
    unittest.main()
