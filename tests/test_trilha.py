"""Trilha comercial: progresso, liberação dos dias pelo supervisor e atendimento com IA (trilha.py)."""
import json, os, shutil, sqlite3, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import trilha
from ai_service import AIService, Config

DEV = '11111111-2222-4333-8444-555555555555'


class Trilha(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.db = Path(self.tmp) / 'r.sqlite3'
        with sqlite3.connect(self.db) as db: trilha.init(db)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_progresso_e_liberacao(self):
        st, r = trilha.save_progress(self.db, {'name': '  Ana   Silva ', 'device': DEV, 'state': {'practice': {'0': True}}})
        self.assertEqual((st, r['approvals']), (200, []))
        self.assertEqual(trilha.supervisor_release(self.db, {'device': DEV, 'day': 0})[1]['approvals'], [0])
        self.assertEqual(trilha.save_progress(self.db, {'name': 'Ana Silva', 'device': DEV, 'state': {}})[1]['approvals'], [0])
        lista = trilha.supervisor_list(self.db)
        self.assertEqual((lista[0]['name'], lista[0]['approvals']), ('Ana Silva', [0]))
        self.assertEqual(trilha.supervisor_release(self.db, {'device': DEV, 'day': 0, 'released': False})[1]['approvals'], [])

    def test_recusa_pedido_invalido(self):
        self.assertEqual(trilha.save_progress(self.db, {'name': 'x', 'device': 'abc', 'state': {}})[0], 400)
        self.assertEqual(trilha.save_progress(self.db, {'name': '', 'device': DEV, 'state': {}})[0], 400)
        self.assertEqual(trilha.save_progress(self.db, {'name': 'x', 'device': DEV, 'state': {'t': 'a' * 400_000}})[0], 413)
        self.assertEqual(trilha.supervisor_release(self.db, {'device': DEV, 'day': 5})[0], 400)

    def test_atendimento_ia(self):
        old = os.environ.get('AI_PROVIDER'); os.environ['AI_PROVIDER'] = 'mock'
        try: ai = AIService(Path(self.tmp) / 'ia.sqlite3', Config())
        finally:
            if old is None: os.environ.pop('AI_PROVIDER', None)
            else: os.environ['AI_PROVIDER'] = old
        self.assertTrue(trilha.ready(ai))
        self.assertFalse(trilha.ready(None))
        st, r = trilha.reply(ai, {'caseId': 0, 'history': [{'role': 'user', 'text': 'Oi'}]}, 'ip')
        self.assertEqual(st, 200); self.assertIn('Marina', r['reply'])
        self.assertEqual(trilha.reply(ai, {'caseId': 9, 'history': [{'role': 'user', 'text': 'Oi'}]}, 'ip')[0], 400)
        longo = [{'role': 'user', 'text': 'a'}] * 61
        self.assertEqual(trilha.reply(ai, {'caseId': 0, 'history': longo}, 'ip')[0], 400)
        self.assertEqual(trilha.reply(None, {'caseId': 0, 'history': [{'role': 'user', 'text': 'Oi'}]}, 'ip')[0], 503)

    def test_casos_iguais_aos_da_pagina(self):
        js = (ROOT / 'trilha' / 'data.js').read_text(encoding='utf-8')
        for c in trilha.CASES:
            self.assertIn(json.dumps(c['opening'], ensure_ascii=False), js)
            self.assertIn(json.dumps(c['brief'], ensure_ascii=False), js)

    def test_pagina_usa_rotas_da_central(self):
        app = (ROOT / 'trilha' / 'app.js').read_text(encoding='utf-8')
        self.assertIn('/api/trilha/progresso', app); self.assertIn('/api/trilha/atendimento-ia', app)
        self.assertNotIn('"/api/progresso"', app)
        sup = (ROOT / 'supervisor.html').read_text(encoding='utf-8')
        self.assertIn("'/api/supervisor/trilha'", sup); self.assertIn("'/api/supervisor/trilha-release'", sup)


if __name__ == '__main__':
    unittest.main()
