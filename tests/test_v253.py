"""Testes da V25.3 (realismo): anexos, mensagens picotadas, robô e modelo aprovado do WhatsApp.

Executar na raiz:  python -m unittest discover -s tests -v
"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ai_service import cand, completion
from test_v25 import V25Base, msg


class AlwaysLow:
    """rng determinístico: sempre 'sorteia' a opção de picotar."""
    def random(self): return 0.0
    def __getattr__(self, name): return getattr(__import__('random').Random(1), name)


class TestAttachments(V25Base):
    def test_audio_attachment_is_returned(self):
        self.script.items = [completion(cand(['oi'], anexos=[{'tipo': 'audio', 'conteudo': 'oi, tô no ônibus, queria saber se dá pra começar este mês'}]))]
        r = self.call()
        self.assertEqual(len(r['reply']['anexos']), 1)
        self.assertEqual(r['reply']['anexos'][0]['tipo'], 'audio')

    def test_unknown_attachment_type_is_ignored(self):
        self.script.items = [completion(cand(['oi'], anexos=[{'tipo': 'video', 'conteudo': 'vídeo qualquer'}]))]
        r = self.call()
        self.assertEqual(r['reply']['anexos'], [])

    def test_fake_payment_receipt_is_blocked(self):
        bad = cand(['segue'], anexos=[{'tipo': 'documento', 'conteudo': 'comprovante de pagamento do pix'}])
        self.script.items = [completion(bad), completion(bad), completion(bad)]
        r = self.call(op={})
        self.assertEqual(r['reply']['anexos'], [])
        self.assertTrue(any('comprovante' in g for g in r['reply']['guardrails']), r['reply']['guardrails'])

    def test_receipt_allowed_after_billing(self):
        self.script.items = [completion(cand(['paguei'], anexos=[{'tipo': 'documento', 'conteudo': 'comprovante de pagamento do pix'}], eventos_solicitados=[{'tipo': 'realizar_pagamento', 'detalhe': ''}]))]
        r = self.call(op={'billed': True})
        self.assertEqual(len(r['reply']['anexos']), 1)


class TestStyleAndChannel(V25Base):
    def test_fragment_splits_long_message_for_picota_style(self):
        self.svc.rng = AlwaysLow()
        reply = {'mensagens': ['Oi, tudo bem? Eu queria saber se esse curso é bom mesmo. Minha prima fez e gostou bastante!']}
        self.svc._fragment(reply, {'estilo_escrita': ['picota as mensagens em várias seguidas']})
        self.assertEqual(len(reply['mensagens']), 3)

    def test_fragment_keeps_message_for_other_styles(self):
        self.svc.rng = AlwaysLow()
        text = 'Oi, tudo bem? Eu queria saber se esse curso é bom mesmo. Minha prima fez e gostou bastante!'
        reply = {'mensagens': [text]}
        self.svc._fragment(reply, {'estilo_escrita': ['frases curtas e diretas']})
        self.assertEqual(reply['mensagens'], [text])

    def test_bot_history_and_hsm_are_labeled_for_the_candidate(self):
        tr = [msg('client', 'Oi'), msg('bot', 'Qual curso você tem interesse?'), msg('client', 'Pedagogia'),
              {'by': 'consultant', 'text': 'Olá! Podemos continuar?', 'time': 't', 'kind': 'hsm'}]
        self.script.items = [completion(cand(['oi, posso sim']))]
        self.call(transcript=tr)
        prompt = self.last_prompt()
        self.assertIn('ROBÔ', prompt)
        self.assertIn('mensagem padrão do WhatsApp', prompt)


if __name__ == '__main__':
    unittest.main()
