"""Testes das melhorias V25 do candidato e da avaliação (sem chave real).

Executar na raiz:  python -m unittest discover -s tests -v
"""
import os, sys, json, time, tempfile, unittest, subprocess, base64, urllib.request, urllib.error, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_service
from ai_service import AIService, Config, CRITERIA
from test_ai_service import Script, cand, completion, evaluation, scenario, free_port

def msg(by, text, t='t'): return {'by': by, 'text': text, 'time': t}

class V25Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ.update({'OPENAI_API_KEY': 'sk-test-local', 'AI_PROVIDER': 'openai', 'OPENAI_MODEL': 'modelo-teste'})
        for k in ('AI_ACCESS_CODE', 'AI_SESSION_TOKEN_LIMIT', 'AI_RATE_LIMIT_PER_MINUTE', 'OPENAI_BASE_URL', 'AI_TIMEOUT_SECONDS'): os.environ.pop(k, None)
        self.script = Script()
        self.svc = AIService(Path(self.tmp) / 'ia.sqlite3', Config(), transport=self.script, rng=random.Random(7))
        self.sess = self.svc.create_session({'clientSessionId': 'v25-cliente-1', 'consultant': 'Teste'})
        self.n = 0
    def call(self, lead=19, transcript=None, op=None, triggers=None, sc=None, clock=0, kind='candidate'):
        self.n += 1
        b = {'sessionId': self.sess['sessionId'], 'token': self.sess['token'], 'leadId': lead, 'turnId': 'v25-turn-%04d' % self.n,
             'scenario': sc or scenario(lead), 'level': 'graduacao', 'clock': 'D+0', 'clockMinute': clock, 'journey': False,
             'transcript': transcript or [msg('client', 'oi'), msg('consultant', 'Oi! Como posso ajudar?')], 'operational': op or {},
             'memory': {}, 'triggers': triggers or [{'type': 'mensagem', 'detail': ''}]}
        st, r = self.svc.handle('POST', '/api/ai/' + kind, json.dumps(b).encode(), '127.0.0.1')
        self.assertEqual(st, 200, r); return r
    def mem(self, lead=19):
        return self.svc.load_memory(self.sess['sessionId'], lead)
    def last_prompt(self):
        return '\n'.join(m['content'] for m in self.script.calls[-1]['messages'])

class TestRepetition(V25Base):
    def test_question_answered_three_times_is_not_repeated(self):
        self.script.items = [completion(cand(['quanto custa a mensalidade?'], perguntas_feitas=[{'tema': 'preco', 'texto': 'quanto custa a mensalidade'}]))]
        self.call()
        self.assertEqual(self.mem()['perguntas'][0]['status'], 'pendente')
        tr = [msg('client', 'quanto custa a mensalidade?')] + [msg('consultant', 'A mensalidade é R$ 271 por mês.')] * 3
        self.script.items = [completion(cand(['mas quanto custa a mensalidade?'])), completion(cand(['blz, e como faço a inscrição?']))]
        r = self.call(transcript=tr)
        self.assertEqual(r['reply']['mensagens'], ['blz, e como faço a inscrição?'])
        self.assertTrue(any('repetiu' in g for g in r['reply']['guardrails']))
        self.assertIn('JÁ respondeu', self.last_prompt())
        self.assertEqual(next(q for q in self.mem()['perguntas'] if q['tema'] == 'preco')['status'], 'respondida')
    def test_partial_allows_one_clarification(self):
        self.script.items = [completion(cand(['quanto tempo dura?'], perguntas_feitas=[{'tema': 'duracao', 'texto': 'quanto tempo dura'}]))]
        self.call()
        tr = [msg('client', 'quanto tempo dura?'), msg('consultant', 'É bem tranquilo, dá pra conciliar!')]
        self.script.items = [completion(cand(['sim mas quantos anos são?'], situacao_temas=[{'tema': 'duracao', 'situacao': 'parcial'}]))]
        r = self.call(transcript=tr); self.assertEqual(r['reply']['mensagens'], ['sim mas quantos anos são?'])
        self.script.items = [completion(cand(['e são quantos anos mesmo?'])), completion(cand(['hm ok']))]
        r = self.call(transcript=tr + [msg('client', 'sim mas quantos anos são?'), msg('consultant', 'Depende do seu ritmo.')])
        self.assertEqual(r['reply']['mensagens'], ['hm ok'])

class TestVocabularyAndPrice(V25Base):
    def test_internal_terms_regenerated(self):
        self.script.items = [completion(cand(['não recebi nada pelo CRM'])), completion(cand(['não recebi nada por mensagem nem por e-mail']))]
        r = self.call(); self.assertEqual(r['reply']['mensagens'], ['não recebi nada por mensagem nem por e-mail'])
        for bad in ['me coloca na fila de Aguardando Resposta', 'meu lead sumiu', 'vi no Bwipo', 'tô Em Atendimento?']:
            self.script.items = [completion(cand([bad])), completion(cand(['ok']))]
            self.assertEqual(self.call()['reply']['mensagens'], ['ok'], bad)
    def test_common_words_not_blocked(self):
        for ok in ['estou aguardando resposta de vocês', 'qual o status da minha inscrição?', 'esse negócio de prova me assusta', 'fiquei perdido com tanta info']:
            self.script.items = [completion(cand([ok]))]
            self.assertEqual(self.call()['reply']['mensagens'], [ok])
    def test_public_reference_has_no_internal_rules_or_prices(self):
        self.assertNotIn('Perdido', self.svc.kb_public); self.assertNotIn('R$', self.svc.kb_public); self.assertNotIn('fila', self.svc.kb_public.lower())
        self.script.items = [completion(cand(['oi']))]; self.call()
        sysmsgs = '\n'.join(m['content'] for m in self.script.calls[-1]['messages'] if m['role'] == 'system')
        self.assertNotIn('registrar como Perdido', sysmsgs); self.assertNotIn('Conferir a combinação no catálogo', sysmsgs)
    def test_price_question_is_induced(self):
        for i in range(2):
            self.script.items = [completion(cand(['ah legal']))]; self.call()
            self.assertNotIn('quanto vai custar', self.last_prompt())
        self.script.items = [completion(cand(['e quanto fica?'], perguntas_feitas=[{'tema': 'preco', 'texto': 'quanto fica'}]))]; self.call()
        self.assertIn('quanto vai custar', self.last_prompt())
        self.assertTrue(self.mem()['preco_perguntado'])
        self.script.items = [completion(cand(['ok']))]; self.call()
        self.assertNotIn('quanto vai custar', self.last_prompt())
    def test_price_not_induced_for_academic_or_when_informed(self):
        sc = scenario(8, type='academic', name='Theo Lima')
        for i in range(3):
            self.script.items = [completion(cand(['ok']))]; self.call(lead=8, sc=sc)
        self.assertNotIn('quanto vai custar', self.last_prompt())
        tr = [msg('client', 'oi'), msg('consultant', 'A mensalidade fica R$ 199.')]
        for i in range(3):
            self.script.items = [completion(cand(['ok']))]; self.call(lead=20, sc=scenario(20, name='Outro'), transcript=tr)
        self.assertNotIn('quanto vai custar', self.last_prompt())

class TestInsistenceDelayForgetVanish(V25Base):
    def test_objection_at_most_twice(self):
        obj = scenario()['objection']
        for i in range(2):
            self.script.items = [completion(cand([obj]))]; self.assertEqual(self.call()['reply']['mensagens'], [obj])
        self.script.items = [completion(cand([obj])), completion(cand(['tá, vou pensar até amanhã']))]
        r = self.call(); self.assertEqual(r['reply']['mensagens'], ['tá, vou pensar até amanhã'])
        self.assertIn('duas vezes', self.last_prompt())
    def test_delay_respects_profile_range(self):
        slow = scenario(6, name='Luís Pires', type='silent')
        for i in range(5):
            self.script.items = [completion(cand(['ok'], atraso_minutos=0))]
            d = self.call(lead=6, sc=slow)['reply']['atraso_minutos']; self.assertTrue(20 <= d <= 90, d)
        fast = scenario(19)  # perfil rápido
        seen = set()
        for i in range(6):
            self.script.items = [completion(cand(['ok'], atraso_minutos=3))]
            d = self.call(sc=fast)['reply']['atraso_minutos']; self.assertTrue(1 <= d <= 5, d); seen.add(d)
        self.assertGreater(len(seen), 1)
    def test_forgetful_student_confirms_only_after_follow_up(self):
        sc = scenario(2, name='Caio Mendes', type='offer')
        self.script.items = [completion(cand(['ok'], ['preencher_formulario']))]
        r = self.call(lead=2, sc=sc, op={'formSent': True}, triggers=[{'type': 'recurso', 'detail': 'formulario de inscricao recebido'}])
        self.assertEqual(r['reply']['eventos_solicitados'], []); self.assertEqual(r['reply']['acoes_nao_avisadas'], ['preencher_formulario'])
        self.assertIn('ESQUECER de avisar', self.last_prompt())
        self.script.items = [completion(cand(['ah sim, já preenchi, esqueci de avisar'], ['preencher_formulario']))]
        r = self.call(lead=2, sc=sc, op={'formSent': True})
        self.assertEqual([e['tipo'] for e in r['reply']['eventos_solicitados']], ['preencher_formulario'])
        self.assertIn('esqueceu de avisar', self.last_prompt()); self.assertEqual(r['reply']['acoes_nao_avisadas'], [])
    def test_non_forgetful_announces_immediately(self):
        self.script.items = [completion(cand(['preenchi o formulário!'], ['preencher_formulario']))]
        r = self.call(op={'formSent': True}, triggers=[{'type': 'recurso', 'detail': 'formulario de inscricao recebido'}])
        self.assertEqual([e['tipo'] for e in r['reply']['eventos_solicitados']], ['preencher_formulario'])
    def test_vanish_and_follow_up(self):
        sc = scenario(6, name='Luís Pires', type='silent')
        self.script.items = [completion(cand(['vou ver e te falo']))]
        r = self.call(lead=6, sc=sc, clock=30)
        self.assertEqual(r['reply']['sumico'], {'ativo': True, 'desde': 30, 'prazo': 360})
        self.script.items = [completion(cand([], intencao='sem_resposta'))]
        tr = [msg('client', 'oi'), msg('consultant', 'oi'), msg('client', 'vou ver e te falo'), msg('consultant', 'E aí?')]
        r = self.call(lead=6, sc=sc, transcript=tr, clock=200)
        self.assertEqual(r['reply']['mensagens'], []); self.assertTrue(r['reply']['sumico']['ativo'])
        self.assertIn('Você tinha sumido', self.last_prompt())
        self.script.items = [completion(cand(['opa, desculpa a demora', 'pode mandar sim']))]
        r = self.call(lead=6, sc=sc, transcript=tr + [msg('consultant', 'Luís, você comentou que só consegue depois das 19h; Contábeis EAD encaixa. Te mando o formulário?')], clock=260)
        self.assertEqual(len(r['reply']['mensagens']), 2); self.assertFalse(r['reply']['sumico']['ativo'])

class TestEvaluationV25(V25Base):
    def test_messages_to_improve(self):
        e = evaluation(); e['mensagens_a_melhorar'] = [{'trecho': 'Oi, Yasmin! Tudo bem? Qual turno?', 'problema': 'Não informou valor.', 'criterio': 'Clareza nas explicações', 'sugestao': 'Oi, Yasmin! ... R$ 271.'},
                                                       {'trecho': 'frase inventada que não existe', 'problema': 'x', 'criterio': 'Inexistente', 'sugestao': 'y'}]
        e['mensagens_exemplares'] = [{'trecho': 'Oi, Yasmin! Tudo bem?', 'motivo': 'acolhedora'}]
        self.script.items = [completion(e)]
        tr = [msg('client', 'Quero ADS'), msg('consultant', 'Oi, Yasmin! Tudo bem? Qual turno?')]
        r = self.call(transcript=tr, kind='evaluate')['evaluation']
        self.assertTrue(r['messagesToImprove'][0]['verbatim']); self.assertFalse(r['messagesToImprove'][1]['verbatim'])
        self.assertEqual(r['messagesToImprove'][1]['criterion'], ''); self.assertEqual(len(r['exemplaryMessages']), 1)
        self.assertIn('mensagens a melhorar', self.script.calls[-1]['messages'][-1]['content'])

class TestMockFlows(unittest.TestCase):
    def test_mock_handles_new_triggers(self):
        body = {'scenario': scenario(), 'operational': {'proofTaken': True}, 'transcript': [], 'triggers': [{'type': 'acao_concluida', 'detail': 'prova'}]}
        out = ai_service.mock_candidate(body); self.assertEqual(out['eventos_solicitados'][0]['tipo'], 'concluir_prova')

class TestServerV25(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(); cls.port = free_port()
        env = dict(os.environ, SUPERVISOR_PASSWORD='senha-supervisor-teste', AI_PROVIDER='mock', PORT=str(cls.port), HOST='127.0.0.1', BWIPO_DB=str(Path(cls.tmp) / 'r.sqlite3'), FEEDBACK_CONSULTOR='liberada', AV3_MIN_SECONDS='0')
        env.pop('OPENAI_API_KEY', None)
        cls.proc = subprocess.Popen([sys.executable, '-I', str(ROOT / 'server.py')], env=env, cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try: urllib.request.urlopen('http://127.0.0.1:%d/health' % cls.port, timeout=1); break
            except Exception: time.sleep(0.1)
    @classmethod
    def tearDownClass(cls): cls.proc.terminate(); cls.proc.wait(5)
    def req(self, path, body=None, auth=False):
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path), data=json.dumps(body).encode() if body is not None else None, method='POST' if body is not None else 'GET', headers={'Content-Type': 'application/json'})
        if auth: r.add_header('Authorization', 'Basic ' + base64.b64encode(b'supervisor:senha-supervisor-teste').decode())
        try:
            with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b'null')
        except urllib.error.HTTPError as e: return e.code, None
    def test_config_and_release(self):
        st, cfg = self.req('/api/config'); self.assertEqual(cfg['feedbackMode'], 'liberada'); self.assertEqual(cfg['clockRatio'], 5); self.assertIn('resultado_vestibular', cfg['times'])
        # V25.25: a AV3 só é aceita com a tentativa aberta pela central (attemptId + token).
        att = self.req('/api/attempts/start', {})[1]; aid = att['attemptId']
        self.req('/api/results', {'assessment': 3, 'name': 'Fulano', 'attemptId': aid, 'attemptToken': att['token'], 'source': 'simulador-carteira', 'completedAt': '2026-12-02T12:00:00Z', 'result': {'grade': 8}})
        self.assertFalse(self.req('/api/results/released?attemptId=' + aid)[1]['released'])
        self.assertEqual(self.req('/api/supervisor/release', {'attemptId': aid})[0], 401)
        st, r = self.req('/api/supervisor/release', {'attemptId': aid}, auth=True); self.assertTrue(r['released'])
        self.assertTrue(self.req('/api/results/released?attemptId=' + aid)[1]['released'])
        rows = self.req('/api/supervisor/results', auth=True)[1]; self.assertTrue(rows[0]['feedbackReleased'])
        self.assertEqual(self.req('/api/results/released?attemptId=../x')[0], 400)
        self.assertEqual(self.req('/conhecimento/exemplos_conversas.json')[0], 404)

if __name__ == '__main__':
    unittest.main()
