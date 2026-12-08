"""Testes da V25.7: a conversa com IA não pode parar antes da matrícula.

O modelo às vezes escreve "paguei", "autorizo" ou "fiz a prova" sem registrar o evento; o servidor completa
o evento (sempre respeitando o pré-requisito operacional). O sumiço também não pode virar conversa morta.

Executar na raiz:  python -m unittest discover -s tests -v
"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ai_service import cand, completion, scenario
from test_v25 import V25Base, msg


def kinds(r): return [e['tipo'] for e in r['reply']['eventos_solicitados']]


class TestInferredEvents(V25Base):
    def test_form_claim_without_event_becomes_event(self):
        self.script.items = [completion(cand(['pronto, já preenchi tudo']))]
        r = self.call(op={'formSent': True})
        self.assertEqual(kinds(r), ['preencher_formulario'])

    def test_authorization_text_becomes_event(self):
        self.script.items = [completion(cand(['Sim, pode seguir com a matrícula!']))]
        r = self.call(op={'approved': True, 'proposal': True})
        self.assertEqual(kinds(r), ['autorizar_matricula'])

    def test_negated_authorization_is_not_an_event(self):
        self.script.items = [completion(cand(['ainda não autorizo, quero pensar']))]
        r = self.call(op={'approved': True, 'proposal': True})
        self.assertEqual(kinds(r), [])

    def test_event_requires_an_express_authorization(self):
        responses = ['ok, vou pensar', 'ainda não autorizo', 'pode seguir se eu conseguir o dinheiro',
                     'posso dizer que autorizo?', 'fechado, mas vou decidir mais tarde']
        for i, response in enumerate(responses):
            with self.subTest(response=response):
                self.script.items = [completion(cand([response], ['autorizar_matricula']))]
                r = self.call(op={'approved': True, 'proposal': True}, clock=150 + i)
                self.assertEqual(kinds(r), [])
                self.assertIn('autorizar_matricula', [e['tipo'] for e in r['reply']['eventos_recusados']])

    def test_authorization_needs_the_proposal(self):
        self.script.items = [completion(cand(['fechado, pode seguir']))]
        r = self.call(op={'approved': True})
        self.assertEqual(kinds(r), [])

    def test_payment_claim_becomes_event_only_after_billing(self):
        self.script.items = [completion(cand(['fiz o pix agora']))]
        self.assertEqual(kinds(self.call(op={'billed': True, 'authorized': True})), ['realizar_pagamento'])

    def test_finished_exam_trigger_confirms_even_without_event(self):
        self.script.items = [completion(cand(['pronto! quando sai o resultado?']))]
        r = self.call(op={'proofSent': True, 'proofTaken': True}, triggers=[{'type': 'acao_concluida', 'detail': 'prova: voce acabou de fazer o vestibular on-line'}])
        self.assertEqual(kinds(r), ['concluir_prova'])

    def test_forgetful_student_confirms_after_follow_up_even_without_event(self):
        sc = scenario(2, name='Caio Mendes', type='offer')
        self.script.items = [completion(cand(['ok']))]
        r = self.call(lead=2, sc=sc, op={'formSent': True}, triggers=[{'type': 'recurso', 'detail': 'formulario de inscricao recebido'}])
        self.assertEqual(kinds(r), []); self.assertEqual(r['reply']['acoes_nao_avisadas'], ['preencher_formulario'])
        self.script.items = [completion(cand(['ah sim, esqueci de te falar']))]
        r = self.call(lead=2, sc=sc, op={'formSent': True})
        self.assertEqual(kinds(r), ['preencher_formulario']); self.assertEqual(r['reply']['acoes_nao_avisadas'], [])

    def test_forgotten_action_already_in_system_is_dropped(self):
        sc = scenario(2, name='Caio Mendes', type='offer')
        self.script.items = [completion(cand(['ok']))]
        self.call(lead=2, sc=sc, op={'formSent': True}, triggers=[{'type': 'recurso', 'detail': 'formulario de inscricao recebido'}])
        self.script.items = [completion(cand(['beleza']))]
        r = self.call(lead=2, sc=sc, op={'formSent': True, 'data': True, 'registered': True})
        self.assertEqual(r['reply']['acoes_nao_avisadas'], []); self.assertNotIn('esqueceu de avisar', self.last_prompt())


class TestVanishNeverStalls(V25Base):
    def _vanish(self):
        sc = scenario(6, name='Luís Pires', type='silent')
        self.script.items = [completion(cand(['vou ver e te falo']))]
        self.assertTrue(self.call(lead=6, sc=sc, clock=30)['reply']['sumico']['ativo'])
        return sc

    def test_whatsapp_template_brings_student_back(self):
        sc = self._vanish()
        tr = [msg('client', 'oi'), msg('consultant', 'oi'), msg('client', 'vou ver e te falo'),
              {'by': 'consultant', 'text': 'Olá! Podemos continuar seu atendimento?', 'time': 't', 'kind': 'hsm'}]
        self.script.items = [completion(cand([], intencao='sem_resposta'))]
        r = self.call(lead=6, sc=sc, transcript=tr, clock=1600)
        self.assertTrue(r['reply']['mensagens']); self.assertFalse(r['reply']['sumico']['ativo'])

    def test_third_attempt_is_answered(self):
        sc = self._vanish()
        tr = [msg('client', 'oi'), msg('consultant', 'oi'), msg('client', 'vou ver e te falo')]
        for i in range(2):
            tr.append(msg('consultant', 'E aí?'))
            self.script.items = [completion(cand([], intencao='sem_resposta'))]
            self.assertEqual(self.call(lead=6, sc=sc, transcript=tr, clock=100 + i)['reply']['mensagens'], [])
        tr.append(msg('consultant', 'Oi, Luís, conseguiu ver?'))
        self.script.items = [completion(cand(['oi, desculpa, ainda tenho interesse']))]
        r = self.call(lead=6, sc=sc, transcript=tr, clock=150)
        self.assertEqual(r['reply']['mensagens'], ['oi, desculpa, ainda tenho interesse']); self.assertFalse(r['reply']['sumico']['ativo'])
        self.assertIn('Não ignore esta mensagem', self.last_prompt())


if __name__ == '__main__':
    unittest.main()
