"""V25.15: ajustes da revisão etapa por etapa (listas A, B, C e itens 23/24 da lista D)."""
import base64
import json
import os
import re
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
import ai_service  # noqa: E402

HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
KB = json.loads((ROOT / 'conhecimento' / 'base_conhecimento.json').read_text(encoding='utf-8'))
CAT = {o['id']: o for o in KB['catalogo'] if 'id' in o}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


class PunicoesCorrigidas(unittest.TestCase):
    def test_promessa_sem_respaldo_por_frase(self):
        self.assertIn('function promiseFlag(text)', HTML)
        self.assertEqual(HTML.count('if(promiseFlag(text))l.flags.push('), 3)
        self.assertNotIn('||includes(text,/nunca muda|sem reajuste', HTML)

    def test_oferta_citada_na_mensagem(self):
        self.assertIn('function offerClaimFlag(s,l,text,mode,pole)', HTML)
        self.assertEqual(HTML.count('offerClaimFlag(s,l,text,mode,pole))'), 2)


class CentralAv3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(); cls.port = free_port()
        env = dict(os.environ, SUPERVISOR_PASSWORD='senha-supervisor-teste', AI_PROVIDER='mock', PORT=str(cls.port), HOST='127.0.0.1',
                   BWIPO_DB=str(Path(cls.tmp) / 'r.sqlite3'), AV3_MIN_SECONDS='0')
        env.pop('OPENAI_API_KEY', None); env.pop('RESULTS_SECRET', None)
        cls.proc = subprocess.Popen([sys.executable, '-I', str(ROOT / 'server.py')], env=env, cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try: urllib.request.urlopen('http://127.0.0.1:%d/health' % cls.port, timeout=1); break
            except Exception: time.sleep(0.1)

    @classmethod
    def tearDownClass(cls): cls.proc.terminate(); cls.proc.wait(5)

    def req(self, path, body=None, auth=False):
        r = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path), data=json.dumps(body).encode() if body is not None else b'', method='POST',
                                   headers={'Content-Type': 'application/json'})
        if auth: r.add_header('Authorization', 'Basic ' + base64.b64encode(b'supervisor:senha-supervisor-teste').decode())
        try:
            with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b'null')
        except urllib.error.HTTPError as e: return e.code, None

    def result(self, aid, a=3, source='simulador-carteira', token=None):
        r = {'assessment': a, 'name': 'Pessoa Teste', 'attemptId': aid, 'completedAt': '2026-12-04T12:00:00Z', 'source': source, 'result': {'grade': 7}}
        if token: r['attemptToken'] = token
        return r

    def test_av3_exige_tentativa_aberta_pela_central(self):
        st, t = self.req('/api/attempts/start', None)
        self.assertEqual(st, 200); self.assertRegex(t['attemptId'], r'^av3-\d+-[0-9a-f]{16}$')
        self.assertEqual(self.req('/api/results', self.result(t['attemptId']))[0], 403)                    # sem token
        self.assertEqual(self.req('/api/results', self.result(t['attemptId'], token='0' * 64))[0], 403)    # token falso
        self.assertEqual(self.req('/api/results', self.result('av3-qualquer', token=t['token']))[0], 403)  # token de outra tentativa
        st, out = self.req('/api/results', self.result(t['attemptId'], token=t['token']))
        self.assertEqual((st, out['inserted']), (200, True))
        rows = self.req('/api/supervisor/results', None, auth=True)
        # O token não fica gravado no resultado.
        self.assertNotIn('attemptToken', json.dumps(rows))

    def test_av1_av2_av4_e_importacao_seguem_iguais(self):
        for a in (1, 2, 4):
            self.assertEqual(self.req('/api/results', self.result(f'av{a}-livre', a=a, source='x'))[0], 200)
        st, out = self.req('/api/supervisor/import', self.result('av3-carteira-legado-1'), auth=True)
        self.assertEqual((st, out['inserted']), (200, True))


class CandidatoIA(unittest.TestCase):
    def test_desistente_nao_autoriza_nem_paga(self):
        self.assertFalse(ai_service.EVENT_REQ['autorizar_matricula']({'proposal': True, 'closed': True}))
        self.assertFalse(ai_service.EVENT_REQ['realizar_pagamento']({'billed': True, 'closed': True}))
        self.assertTrue(ai_service.EVENT_REQ['realizar_pagamento']({'billed': True}))

    def test_lembrete_de_cobranca(self):
        sc = {'id': 1, 'name': 'Pessoa', 'course': 'Administração', 'type': 'offer'}
        body = {'scenario': sc, 'operational': {'billed': True}, 'transcript': [], 'triggers': [{'type': 'lembrete', 'detail': 'cobranca pendente: voce recebeu a cobranca'}]}
        out = ai_service.mock_candidate(body)
        self.assertEqual(out['eventos_solicitados'][0]['tipo'], 'realizar_pagamento')
        body['operational'] = {'billed': True, 'closed': True}
        self.assertEqual(ai_service.mock_candidate(body)['eventos_solicitados'], [])
        self.assertIn("type:'lembrete',detail:'cobranca pendente", HTML)


class PrecosBwipo(unittest.TestCase):
    def test_cursos_dos_cenarios(self):
        self.assertEqual(KB['versao'], 'KB-V25-1.20')
        self.assertEqual((CAT[1]['mensalidade'], CAT[1]['condicao_bwipo']['base']), (138.95, 163.47))
        self.assertEqual((CAT[0]['mensalidade'], CAT[0]['condicao_bwipo']['base']), (249.49, 293.52))
        self.assertEqual((CAT[29]['condicao_bwipo']['parcelas'], CAT[29]['mensalidade']), (15, 151.53))
        for i in (16, 27):
            self.assertFalse(CAT[i]['disponivel'])
        # V25.17: 2, 6, 13 e 28 saíram da base (não existem no site da Cruzeiro do Sul Virtual)
        # V25.23: Radiologia (12) também saiu (curso descontinuado)
        self.assertNotIn(12, CAT)

    def test_html_offline_igual_a_base(self):
        m = re.search(r'const bwipoPricing=\{\n(.*?)\n\};', HTML, re.S)
        html = {int(k): json.loads(v) for k, v in re.findall(r'^ *(\d+):(\{.*\}),?$', m.group(1), re.M)}
        kb = {i: o['condicao_bwipo'] for i, o in CAT.items() if isinstance(o.get('condicao_bwipo'), dict)}
        self.assertEqual(html, kb)
        unav = json.loads(re.search(r'const kbUnavailable=(\[[^\]]*\]);', HTML).group(1))
        self.assertEqual(unav, sorted(i for i, o in CAT.items() if o.get('disponivel') is False))


class FluxoRealista(unittest.TestCase):
    def test_relogio_em_passos(self):
        self.assertIn('function stepClock(s,to){while(s.clock<to)clock(s,Math.min(5,to-s.clock));tickCommitments(s);}', HTML)

    def test_desistencia_registrada_e_bloqueio(self):
        self.assertIn('const lossOk=!!o.closed&&', HTML)
        self.assertIn("'O candidato desistiu. Retome o interesse pela conversa antes de seguir com a matrícula.'", HTML)
        self.assertIn('autorizar_matricula:()=>recordCandidateAuthorization(l),', HTML)
        self.assertIn('if(!o.proposal||o.authorized||o.closed)return false;', HTML)

    def test_proposta_e_portal(self):
        self.assertIn('as demais vencem no dia 10, já com o desconto de pontualidade', HTML)
        self.assertIn("i===0?plan.firstDue:`10/${p2(m0+i)}/${plan.year}`", HTML)
        self.assertIn('function enrollmentLocation(location)', HTML)
        self.assertIn('polo:l.site.loc.polo,forma:ingresso', HTML)
        self.assertIn('prod=(insOff&&l.products.find(', HTML)

    def test_documentos_e_ingresso(self):
        self.assertIn('const isIdDoc=m=>', HTML)
        self.assertIn("Peça ao candidato, pela conversa, o documento da forma de ingresso", HTML)
        self.assertIn("(6+h%20).toFixed(1)+' de 25'", HTML)
        self.assertIn('<small>Ensino médio</small>', HTML)

    def test_textos_ao_candidato(self):
        self.assertIn('const pubDur=', HTML)
        self.assertIn('if(k.duracao)o.duration=pubDur(k.duracao);', HTML)
        self.assertNotIn('foi aprovado(a)', HTML)
        self.assertNotIn('obrigada(o)', HTML)
        self.assertNotIn('O CPF fictício aparece na ficha do negócio', HTML)
        self.assertIn('Use o CPF que o candidato informou no formulário', HTML)
        self.assertNotIn('48h para começar', HTML)


if __name__ == '__main__':
    unittest.main()
