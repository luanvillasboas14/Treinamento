"""V25.18: nova nomenclatura dos cursos no portal (comunicado de 07/12/2026)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
KB = json.loads((ROOT / 'conhecimento' / 'base_conhecimento.json').read_text(encoding='utf-8'))
BY = {o['id']: o for o in KB['catalogo']}
NOVOS = {101: 'Gestão de Eventos', 103: 'Serviços Judiciais e Notariais', 115: 'Investigação e Perícia Judicial',
         129: 'Produção Multimídia', 138: 'Segurança Cibernética'}
ANTIGOS = ('Cibersegurança', 'Perícia Judicial e Extrajudicial', 'Produção Midiática', 'Serviços Jurídicos e Notariais')


class NomenclaturaPortal(unittest.TestCase):
    def test_nomes_novos_na_base_e_no_html(self):
        self.assertEqual(KB['versao'], 'KB-V25-1.15')
        for i, nome in NOVOS.items():
            self.assertEqual(BY[i]['curso'], nome)
            self.assertIn(f'[{i},"{nome}",', HTML)
        self.assertNotIn('Gestão de Serviços Judiciais', HTML)

    def test_nomes_antigos_nao_aparecem_como_curso(self):
        cursos = {o['curso'] for o in KB['catalogo']}
        for antigo in ANTIGOS + ('Eventos',):
            self.assertNotIn(antigo, cursos)
        for antigo in ANTIGOS:
            self.assertNotIn(f'"{antigo}"', HTML)

    def test_mapa_de_nomenclatura(self):
        mapa = KB['nomenclatura_portal']['antigo_para_novo']
        self.assertEqual(set(mapa.values()), set(NOVOS.values()))
        self.assertFalse(BY[129]['disponivel'])  # segue sem preço confirmado


if __name__ == '__main__':
    unittest.main()
