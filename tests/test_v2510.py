"""Referência dos encontros presenciais no semipresencial."""

import json
import unittest
from pathlib import Path

import ai_service

ROOT = Path(__file__).resolve().parents[1]


class TestEncontrosSemipresenciais(unittest.TestCase):
    def setUp(self):
        self.kb = json.loads((ROOT / 'conhecimento/base_conhecimento.json').read_text(encoding='utf-8'))
        self.html = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')

    def test_catalogo_orienta_polo_a_partir_do_segundo_semestre(self):
        for offer in self.kb['catalogo']:
            if offer['modalidade'] == 'Semipresencial':
                self.assertIn('comparecer ao polo', offer['atividades_presenciais'])
                self.assertIn('a partir do 2º semestre', offer['atividades_presenciais'])

    def test_sem_atalhos_4_0(self):
        self.assertNotIn('const bwipo40Models', self.html)
        self.assertNotIn(' 4.0","', self.html)
        self.assertNotIn(' 4.0", "', self.html)
        self.assertIn('"semipresencial"', self.html)
        self.assertIn('"encontros-presenciais"', self.html)

    def test_referencia_da_ia_desconsidera_campus_legado(self):
        old = {'modalidade': 'Semipresencial', 'campus': 'Tatuapé ou Itu'}
        self.assertIn('polo da turma', ai_service.local_of(old))
        self.assertIn('a partir do 2º semestre', ai_service.local_of(old))
        self.assertNotIn('Tatuapé', ai_service.local_of(old))


if __name__ == '__main__':
    unittest.main()
