"""Testes da V25.10: campus e horário dos cursos com modelo "/<curso> 4.0" no Bwipo.

Executar na raiz:  python -m unittest discover -s tests -v
"""
import json, re, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ai_service

DEFINED = {'Fisioterapia', 'Nutrição', 'Farmácia', 'Biomedicina', 'Fonoaudiologia', 'Estética e Cosmética',
           'Engenharia Civil', 'Engenharia de Produção', 'Agronomia', 'Radiologia', 'Zootecnia',
           'Arquitetura e Urbanismo', 'Engenharia Ambiental', 'Engenharia Elétrica', 'Engenharia Mecânica',
           'Engenharia Mecatrônica', 'Óptica e Optometria'}


class TestCampus40(unittest.TestCase):
    def setUp(self):
        self.kb = json.loads((ROOT / 'conhecimento/base_conhecimento.json').read_text(encoding='utf-8'))
        self.html = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')

    def test_only_4_0_courses_have_campus(self):
        for o in self.kb['catalogo']:
            if o['modalidade'] != 'Semipresencial': continue
            if o['curso'] in DEFINED and o.get('disponivel', True):
                self.assertTrue(o['campus'], o['curso']); self.assertIn('presenciais', o['turno'])
            else:
                self.assertFalse(o.get('campus'), o['curso'])

    def test_presential_activities_never_say_polo(self):
        for o in self.kb['catalogo']:
            if o['modalidade'] == 'Semipresencial':
                self.assertNotIn('polo', o.get('atividades_presenciais', '').lower(), o['curso'])

    def test_front_and_kb_agree(self):
        info = json.loads(re.search(r'const CAMPUS_INFO=(\{.*?\});', self.html).group(1))
        self.assertEqual(set(info), DEFINED)
        for o in self.kb['catalogo']:
            if o['curso'] in info and o.get('campus'):
                self.assertEqual((o['campus'], o['turno']), (info[o['curso']]['campus'], info[o['curso']]['horario']))

    def test_slash_4_0_models_exist(self):
        m = json.loads(re.search(r'const bwipo40Models=(\[.*?\]);', self.html, re.S).group(1))
        self.assertCountEqual([course for _, course in m], DEFINED | {'Gerontologia'})
        self.assertIn(['fisio 4.0', 'Fisioterapia'], m)
        self.assertNotIn('semiCourses', self.html)
        self.assertIn('"encontros-presenciais"', self.html)

    def test_local_of_shows_campus(self):
        self.assertEqual(ai_service.local_of({'modalidade': 'Semipresencial', 'campus': 'Tatuapé ou Itu'}), 'campus Tatuapé ou Itu')


if __name__ == '__main__':
    unittest.main()
