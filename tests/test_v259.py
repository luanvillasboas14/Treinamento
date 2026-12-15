"""Testes da V25.9: perguntas repetidas, áudio do consultor, boleto, campus/polos e Black Friday encerrada.

Executar na raiz:  python -m unittest discover -s tests -v
"""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_service
from test_ai_service import cand, completion
from test_v25 import V25Base, msg


class TestRepeatedQuestions(V25Base):
    def test_price_explained_before_the_question_is_not_asked_again(self):
        tr = [msg('client', 'oi, quero Administração'), msg('consultant', 'Oi! Administração EAD fica R$ 129 por mês, com taxa de matrícula de R$ 20.')]
        self.script.items = [completion(cand(['e quanto fica a mensalidade?'])), completion(cand(['legal, e como faço a inscrição?']))]
        r = self.call(transcript=tr)
        self.assertEqual(r['reply']['mensagens'], ['legal, e como faço a inscrição?'])
        self.assertTrue(any('já explicou' in g for g in r['reply']['guardrails']), r['reply']['guardrails'])

    def test_explained_topics_go_to_the_prompt(self):
        tr = [msg('client', 'oi'), msg('consultant', 'O curso tem duração de 8 semestres e começa na turma de fevereiro.')]
        self.script.items = [completion(cand(['entendi']))]
        self.call(transcript=tr)
        p = self.last_prompt()
        self.assertIn('duração do curso', p); self.assertIn('quando começa', p)

    def test_reais_counts_as_price_answer(self):
        self.assertIn('preco', ai_service.explained_topics([msg('consultant', 'fica 129 reais por mês')]))

    def test_polo_to_be_defined_answers_location(self):
        self.assertIn('polo', ai_service.explained_topics([msg('consultant', 'o polo e o horário ainda serão divulgados')]))


class TestConsultantAudioAndBoleto(V25Base):
    def test_consultant_audio_is_labeled_for_the_candidate(self):
        tr = [msg('client', 'oi'), {'by': 'consultant', 'text': '[áudio] oi, tudo bem? te explico o curso', 'time': 't', 'kind': 'media'}]
        self.script.items = [completion(cand(['oi, ouvi sim']))]
        self.call(transcript=tr)
        self.assertIn('CONSULTOR (mandou um áudio; transcrição)', self.last_prompt())

    def test_boleto_paid_waits_compensation(self):
        self.assertFalse(ai_service.EVENT_REQ['realizar_pagamento']({'billed': True, 'boletoPaid': True}))
        self.assertTrue(ai_service.EVENT_REQ['realizar_pagamento']({'billed': True}))


class TestKnowledgeV259(unittest.TestCase):
    def setUp(self):
        self.kb = json.loads((ROOT / 'conhecimento/base_conhecimento.json').read_text(encoding='utf-8'))

    def test_ead_in_all_poles_and_semipresencial_at_pole(self):
        for o in self.kb['catalogo']:
            if o['modalidade'] == 'EAD': self.assertIn('Todos os polos', o['polo'])
            if o['modalidade'] == 'Semipresencial': self.assertIn('a partir do 2º semestre', o['atividades_presenciais'])
        self.assertEqual(ai_service.local_of({'modalidade': 'Semipresencial', 'campus': None}), 'polo da turma (encontros presenciais obrigatórios a partir do 2º semestre)')

    def test_black_friday_is_over_everywhere(self):
        for f in ('conhecimento/perfis_candidatos.json', 'conhecimento/exemplos_conversas.json'):
            self.assertNotIn('black', (ROOT / f).read_text(encoding='utf-8').lower(), f)
        self.assertIn('encerrou', self.kb['padroes_reais']['campanha'])
        self.assertTrue(any('Black' in x for x in self.kb['informacoes_corretas_e_erradas']['erradas']))

    def test_faster_analysis_times(self):
        t = self.kb['regras_simulacao']['tempos_minutos']
        self.assertEqual((t['analise_enem'], t['analise_documental']), (90, 120))
        self.assertGreater(t['compensacao_boleto'], t['aluno_paga'])


if __name__ == '__main__':
    unittest.main()
