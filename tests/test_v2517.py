"""V25.17: catálogo da AV3 conferido no site da Cruzeiro do Sul Virtual (07/12/2026)."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
KB = json.loads((ROOT / 'conhecimento' / 'base_conhecimento.json').read_text(encoding='utf-8'))
PERFIS = json.loads((ROOT / 'conhecimento' / 'perfis_candidatos.json').read_text(encoding='utf-8'))['perfis']
BY = {o['id']: o for o in KB['catalogo']}


class CatalogoDoSite(unittest.TestCase):
    def test_ofertas_inexistentes_sairam_da_base(self):
        for i in (2, 6, 13, 28):
            self.assertNotIn(i, BY)
        semi = {o['curso'] for o in KB['catalogo'] if o['modalidade'] == 'Semipresencial'}
        for c in ('Análise e Desenvolvimento de Sistemas', 'Administração', 'Ciências Contábeis', 'Zootecnia'):
            self.assertNotIn(c, semi)
        self.assertEqual((BY[5]['curso'], BY[5]['modalidade']), ('Análise e Desenvolvimento de Sistemas', 'EAD'))
        self.assertEqual(KB['versao'], 'KB-V25-1.17')

    def test_frontend_tira_do_catalogo_sem_renumerar(self):
        self.assertIn('const REMOVED_OFFER_IDS=new Set([2,6,12,13,28,69,70,71,73,74,75]);', HTML)
        self.assertEqual(HTML.count('catalog:liveCatalog('), 3)
        self.assertIn('if(REMOVED_OFFER_IDS.has(o.id))continue;', HTML)
        # o array continua com as posições (o id é o índice usado por isGrad)
        self.assertIn('["Análise e Desenvolvimento de Sistemas","Semipresencial",0]', HTML)

    def test_cenarios_apontam_para_ofertas_reais(self):
        raw = re.findall(r'\["([^"]+)","([^"]+)",(\d+),\d+,\d+,"(?:offer|budget|alternative|rgm|support|silent|defer|bill|result|academic|outside|closed|Fácil|Intermediário|Difícil)"', HTML)
        self.assertTrue(raw)
        for name, course, offer in raw:
            if name in ('Otávio Luz', 'Ana Assis'):
                continue  # casos de curso não ofertado
            self.assertNotIn(int(offer), (2, 6, 12, 13, 28, 69, 70, 71, 73, 74, 75), name)
        self.assertIn('"Quero fazer ADS EAD. Dá pra me ajudar desde o começo?"', HTML)
        self.assertIn('["Dora Fonseca","Gestão Hospitalar",15,', HTML)
        self.assertIn('Administração EAD com vocês sai R$ 156', HTML)
        self.assertNotIn('ADS semipresencial ainda serão divulgados', HTML)

    def test_zootecnia_nao_ofertada(self):
        self.assertNotIn('"Zootecnia":{"campus"', HTML)
        self.assertNotIn('["zootecnia 4.0","Zootecnia"]', HTML)
        self.assertIn('Zootecnia', KB['cursos_nao_ofertados'])
        self.assertIn('Radiologia e Zootecnia não são ofertadas', HTML)
        # V25.23: Radiologia descontinuada
        self.assertNotIn('"Radiologia":{"campus"', HTML)
        self.assertNotIn('["radiologia 4.0","Radiologia"]', HTML)
        self.assertNotIn('Radiologia', KB['locais']['cursos_com_local_definido'])
        self.assertNotIn('Zootecnia', KB['locais']['cursos_com_local_definido'])
        self.assertIn('não oferece Zootecnia', PERFIS['12']['desfechos_possiveis'][0])

    def test_mbas_com_nome_do_site(self):
        self.assertEqual(BY[29]['curso'], 'MBA em Gerenciamento de Projetos')
        self.assertEqual(BY[31]['curso'], 'MBA Gestão Estratégica de Pessoas')
        self.assertIn('["MBA em Gerenciamento de Projetos","EAD",7,', HTML)
        self.assertIn('["MBA Gestão Estratégica de Pessoas","EAD",1,', HTML)
        for i in (29, 30, 31, 32, 41):
            self.assertNotIn('a confirmar', BY[i]['duracao'])

    def test_enfermagem_so_retorno_ou_transferencia(self):
        self.assertIn('retomar o curso ou se transferir', KB['cursos_nao_ofertados_obs'])
        self.assertFalse(BY[33]['disponivel'])

    def test_perfis_coerentes(self):
        self.assertEqual(PERFIS['19']['objetivo'], 'ADS EAD.')
        self.assertEqual(PERFIS['23']['objetivo'], 'Administração EAD.')
        self.assertEqual(PERFIS['27']['objetivo'], 'Gestão Hospitalar semipresencial.')
        self.assertNotIn('R$ 203', json.dumps(PERFIS['9'], ensure_ascii=False))


if __name__ == '__main__':
    unittest.main()
