"""V25.22: IA chamada direto (sem abrir sessão, sem token) e sem teto de consumo por padrão."""
import json, os, shutil, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ai_service
from ai_service import AIService, Config

HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
ENV = ('AI_PROVIDER', 'AI_SESSION_TOKEN_LIMIT', 'AI_SESSION_CALL_LIMIT', 'AI_SESSION_COST_LIMIT_USD', 'AI_ACCESS_CODE')


class SemSessao(unittest.TestCase):
    def setUp(self):
        self.old = {k: os.environ.get(k) for k in ENV}
        for k in ENV: os.environ.pop(k, None)
        os.environ['AI_PROVIDER'] = 'mock'
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        for k, v in self.old.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def body(self, turn='turno-0001'):
        return {'clientSessionId': 'tentativa-direta-1', 'consultant': 'Teste', 'leadId': 19, 'turnId': turn,
                'scenario': {'id': 19, 'name': 'Yasmin Melo', 'course': 'Pedagogia', 'type': 'rgm', 'level': 'Fácil', 'facts': 'x', 'objective': 'x'},
                'transcript': [{'by': 'client', 'text': 'Oi', 'time': 't'}, {'by': 'consultant', 'text': 'Olá! Como posso ajudar?', 'time': 't'}],
                'operational': {}, 'memory': {}, 'triggers': [{'type': 'mensagem', 'detail': ''}]}

    def test_sem_teto_por_padrao(self):
        cfg = Config()
        self.assertEqual((cfg.session_token_limit, cfg.session_call_limit, cfg.session_cost_limit), (0, 0, 0))

    def test_chamada_direta_sem_sessao_nem_token(self):
        svc = AIService(Path(self.tmp) / 'ia.sqlite3', Config())
        st, r = svc.handle('POST', '/api/ai/candidate', json.dumps(self.body()).encode(), 'ip')
        self.assertEqual(st, 200, r)
        st, r2 = svc.handle('POST', '/api/ai/candidate', json.dumps(self.body('turno-0002')).encode(), 'ip')
        self.assertEqual(st, 200, r2)
        with svc._db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM ai_sessions WHERE client_session='tentativa-direta-1'").fetchone()[0], 1)

    def test_identificador_invalido_recusado(self):
        svc = AIService(Path(self.tmp) / 'ia.sqlite3', Config())
        b = self.body(); b['clientSessionId'] = 'x'
        self.assertEqual(svc.handle('POST', '/api/ai/candidate', json.dumps(b).encode(), 'ip')[0], 400)

    def test_codigo_de_acesso_vale_na_chamada_direta(self):
        os.environ['AI_ACCESS_CODE'] = 'codigo-secreto'
        svc = AIService(Path(self.tmp) / 'ia.sqlite3', Config())
        self.assertEqual(svc.handle('POST', '/api/ai/candidate', json.dumps(self.body()).encode(), 'ip')[0], 403)
        b = dict(self.body(), accessCode='codigo-secreto')
        self.assertEqual(svc.handle('POST', '/api/ai/candidate', json.dumps(b).encode(), 'ip')[0], 200)

    def test_pagina_nao_abre_sessao(self):
        self.assertNotIn('aiPost("/api/ai/session"', HTML)
        self.assertIn('const aiIdent=s=>({sessionId:s.ai.sessionId,token:s.ai.token,clientSessionId:s.ai.clientSessionId', HTML)
        self.assertIn('realism:{eventos:(realismOf(l).eventos||[]).slice(-12)},...aiIdent(s),', HTML)


if __name__ == '__main__':
    unittest.main()
