import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
KB = json.loads((ROOT / 'conhecimento' / 'base_conhecimento.json').read_text(encoding='utf-8'))

# V25.24: produtos "2.0 para egressos" inativos no Bwipo (conferido em 10/12/2026)
INATIVOS = (69, 70, 71, 73, 74, 75)


class SoCursosAtivosNoBwipo(unittest.TestCase):
    def test_fora_da_base(self):
        ids = {o['id'] for o in KB['catalogo']}
        for i in INATIVOS:
            self.assertNotIn(i, ids)
        self.assertTrue(any('Engenharia Ambiental 2.0 para egressos' in c for c in KB['cursos_nao_ofertados']))
        self.assertTrue(any('Engenharia de Produção 2.0 para egressos' in c for c in KB['cursos_nao_ofertados']))

    def test_fora_do_catalogo_da_sessao(self):
        ids = set(map(int, re.search(r'const REMOVED_OFFER_IDS=new Set\(\[([\d,]+)\]\);', HTML).group(1).split(',')))
        self.assertTrue(set(INATIVOS) <= ids)
        for i in INATIVOS:
            self.assertNotRegex(HTML, r'\n %d:\{"base":' % i)
            self.assertNotRegex(HTML, r'\n \[%d,"Engenharia' % i)
        # as versões regulares continuam ofertadas
        by = {o['id']: o for o in KB['catalogo']}
        self.assertEqual((by[68]['curso'], by[68]['disponivel']), ('Engenharia Ambiental', True))
        self.assertEqual((by[11]['curso'], by[11]['disponivel']), ('Engenharia de Produção', True))
        self.assertNotIn(68, ids)
        self.assertNotIn(11, ids)


if __name__ == '__main__':
    unittest.main()
