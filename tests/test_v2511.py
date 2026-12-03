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

    def test_radiologia_zootecnia_offered_semipresencial(self):
        by = {o['id']: o for o in self.kb['catalogo']}
        for i, c in ((12, 'Radiologia'), (13, 'Zootecnia')):
            self.assertEqual((by[i]['curso'], by[i]['modalidade'], by[i]['disponivel']), (c, 'Semipresencial', True))
            self.assertEqual(by[i]['campus'], 'Tatuapé')
            self.assertNotIn(c, self.kb['cursos_nao_ofertados'])

    def test_scenarios_keep_their_purpose(self):
        self.assertIn('["Ana Assis","Enfermagem",12,4,17,"outside"', self.html)
        self.assertIn('Enfermagem', self.kb['cursos_nao_ofertados'])
        self.assertIn('Zootecnia 100% EAD', self.html)

    def test_mock_closed_student_leaves_when_told_only_semipresencial(self):
        import re
        rx = r'nao (temos|ofertamos)|indisponiv|nao e ofertad|(nao (tem|existe|ha|oferecemos)|sem)\b.{0,30}(100% )?ead|(so|somente|apenas) (no )?semipresencial'
        self.assertIn(rx, (ROOT / 'ai_service.py').read_text(encoding='utf-8'))
        for t in ('Zootecnia não tem EAD, é só no semipresencial', 'Não existe Zootecnia 100% EAD'):
            self.assertTrue(re.search(rx, ai_service.norm(t)), t)


if __name__ == '__main__':
    unittest.main()
