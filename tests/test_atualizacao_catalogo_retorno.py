import json
from pathlib import Path
import unittest

from ai_service import decision_postponed, same_day_return_delays
from test_ai_service import cand, completion, scenario
from test_v25 import V25Base, msg

ROOT = Path(__file__).resolve().parents[1]


class TestReturns(V25Base):
    def request_turn(self, transcript, local_time, turn_id):
        body = {
            'sessionId': self.sess['sessionId'], 'token': self.sess['token'],
            'leadId': 19, 'turnId': turn_id, 'scenario': scenario(19),
            'level': 'graduacao', 'clockMinute': 540, 'clockTime': local_time,
            'operational': {}, 'transcript': transcript, 'triggers': [{'type': 'mensagem'}],
        }
        status, answer = self.svc.handle('POST', '/api/ai/candidate', json.dumps(body).encode(), 'test')
        self.assertEqual(status, 200, answer)
        return answer['reply']

    def test_past_return_is_rewritten(self):
        self.script.items = [
            completion(cand(['Me chama hoje às 9h.'])),
            completion(cand(['Pode me chamar amanhã às 9h?'])),
        ]
        answer = self.request_turn([msg('consultant', 'Qual horário é melhor para retorno?')], '18:30', 'retorno-futuro-1')
        self.assertEqual(answer['mensagens'], ['Pode me chamar amanhã às 9h?'])
        self.assertTrue(any('horário que já passou' in detail for detail in answer['guardrails']))

    def test_decision_cannot_repeat_same_wait(self):
        self.script.items = [
            completion(cand(['Vou pensar hoje à noite.'], interesse=7)),
            completion(cand(['Vou decidir mais tarde.'], interesse=7)),
        ]
        history = [msg('client', 'Vou decidir hoje à noite.'), msg('consultant', 'Oi, conseguiu decidir?')]
        answer = self.request_turn(history, '19:00', 'retorno-decisao-1')
        self.assertFalse(any(decision_postponed(text) for text in answer['mensagens']))
        self.assertIn('próximo passo', answer['mensagens'][0])

    def test_competence_and_tomorrow(self):
        self.assertEqual(same_day_return_delays('Me chama às 8h30.', '09:15'), [-45])
        self.assertEqual(same_day_return_delays('Pode voltar amanhã às 8h30.', '09:15'), [])
        self.assertEqual(same_day_return_delays('Pode me chamar às 8 da noite?', '19:45'), [15])
        self.assertEqual(same_day_return_delays('A aula tem 80 horas.', '19:45'), [])


class TestCatalog(unittest.TestCase):
    def test_source_offers_are_distinct_and_prices_are_not_guessed(self):
        kb = json.loads((ROOT / 'conhecimento/base_conhecimento.json').read_text(encoding='utf-8'))
        offers = kb['catalogo']
        self.assertEqual(len({x['id'] for x in offers}), len(offers))
        known = next(o for o in offers if o['curso'] == 'Análise de Dados de Alta Performance')
        self.assertEqual(known['modalidade'], 'EAD')
        self.assertEqual(known['mensalidade'], 180)
        self.assertEqual(known['condicao_bwipo']['base'], 200)
        self.assertEqual(known['condicao_bwipo']['inicial'], 49)
        self.assertTrue(known['fonte_url'].startswith('https://cursos.cruzeirodosulvirtual.com.br/'))
        # Conferido no Bwipo em 04/12/2026: base 157,80, cota 10% = 142,02 (mesmo valor da mensagem do produto).
        coop = next(o for o in offers if o['curso'] == 'Gestão de Cooperativas')
        self.assertEqual((coop['condicao_bwipo']['base'], coop['mensalidade']), (157.8, 142.02))
        # Curso sem produto no Bwipo não recebe preço inventado: fica indisponível.
        sem_produto = next(o for o in offers if o['curso'] == 'Produção Multimídia')
        self.assertIsNone(sem_produto['mensalidade'])
        self.assertFalse(sem_produto['disponivel'])
        post = next(o for o in offers if o['id'] == 9)
        self.assertEqual((post['condicao_bwipo']['parcelas'], post['mensalidade']), (12, 179.96))
        self.assertIn('ingresso direto', kb['ingresso']['pos_requisito'].lower())
