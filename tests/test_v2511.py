"""Testes da V25.11: taxas e oferta alinhadas aos modelos do Bwipo; cenários 11 e 12 reescritos.

Executar na raiz:  python -m unittest discover -s tests -v
"""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_service


class TestBwipoAlignment(unittest.TestCase):
    def setUp(self):
        self.kb = json.loads((ROOT / 'conhecimento/base_conhecimento.json').read_text(encoding='utf-8'))
        self.html = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')

    def test_fees(self):
        # decisão da operação: graduação R$ 49; pós R$ 99 (modelo "Aceite - Pós" do Bwipo)
        self.assertEqual(self.kb['condicoes_comerciais']['taxa_inscricao'], {'graduacao': 49, 'pos': 99})
        self.assertIn('"Pós-graduação"?99:49', self.html)
        self.assertNotIn('R$ 20', (ROOT / 'conhecimento/exemplos_conversas.json').read_text(encoding='utf-8'))
        self.assertIn('mec-semipresencial', self.html)
        self.assertEqual(len(self.kb['padroes_reais']['conversas_ganhas_dez2026']), 10)

    def test_radiologia_offered_semipresencial(self):
        # V25.17: Zootecnia saiu (não existe no site da Cruzeiro do Sul Virtual em 07/12/2026)
        by = {o['id']: o for o in self.kb['catalogo']}
        self.assertEqual((by[12]['curso'], by[12]['modalidade'], by[12]['disponivel']), ('Radiologia', 'Semipresencial', True))
        self.assertEqual(by[12]['campus'], 'Tatuapé')
        self.assertNotIn('Radiologia', self.kb['cursos_nao_ofertados'])
        self.assertNotIn(13, by)
        self.assertIn('Zootecnia', self.kb['cursos_nao_ofertados'])

    def test_scenarios_keep_their_purpose(self):
        self.assertIn('["Ana Assis","Enfermagem",12,4,17,"outside"', self.html)
        self.assertIn('Enfermagem', self.kb['cursos_nao_ofertados'])
        self.assertIn('["Otávio Luz","Zootecnia",13,4,17,"closed","Tenho interesse só em Zootecnia', self.html)

    def test_mock_closed_student_leaves_when_told_not_offered(self):
        import re
        rx = r'nao (temos|ofertamos|oferecemos|tem|existe|ha)|indisponiv|nao e ofertad|fora do catalogo'
        self.assertIn(rx, (ROOT / 'ai_service.py').read_text(encoding='utf-8'))
        for t in ('Não temos Zootecnia, infelizmente', 'Zootecnia não é ofertada pela Cruzeiro do Sul Virtual'):
            self.assertTrue(re.search(rx, ai_service.norm(t)), t)
        self.assertIsNone(re.search(rx, ai_service.norm('Zootecnia é só no semipresencial')))


if __name__ == '__main__':
    unittest.main()
