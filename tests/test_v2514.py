"""V25.14: somente os nossos polos e documento de identificação obrigatório para gerar o RGM."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
KB = json.loads((ROOT / 'conhecimento' / 'base_conhecimento.json').read_text(encoding='utf-8'))
NOSSOS = {'Vila Mariana', 'Barra Funda', 'Santana 2', 'Taboão da Serra, Jd. Mituzi', 'Sapopemba', 'Freguesia do Ó', 'Vila Prudente 2',
          'Campinas', 'Capivari', 'Itapira', 'Taboão da Serra, Centro', 'Ibirapuera', 'Morumbi', 'Cupecê', 'Vila Gustavo', 'São Mateus'}


class NossosPolos(unittest.TestCase):
    def test_lista_no_simulador(self):
        m = re.search(r'const OUR_POLES=(\[.*?\]\]);', HTML)
        polos = json.loads(m.group(1))
        self.assertEqual({p[0] for p in polos}, NOSSOS)
        self.assertIn(['Campinas', '', 'Campinas'], polos)
        self.assertTrue(all(p[1] == '' for p in polos))  # sem código
        self.assertFalse(any('codigo' in p for p in KB['polos']))
        self.assertIn('const poles=OUR_POLES.map(p=>p[0]);', HTML)
        for antigo in ('"Guarulhos Centro"', '"Pinheiros"', '"Vila Ema"', '"Santo André"', '"Osasco"'):
            self.assertNotIn(antigo, HTML)

    def test_lista_na_base(self):
        self.assertEqual({p['nome'] for p in KB['polos']}, NOSSOS)
        self.assertEqual(KB['versao'], 'KB-V25-1.11')

    def test_polo_filtrado_pela_cidade(self):
        self.assertIn('const poles=poles_all().filter(p=>loc.cidade&&poleCity(p)===loc.cidade);', HTML)
        self.assertIn("'Selecione a cidade primeiro'", HTML)
        self.assertIn("document.addEventListener('change',e=>{const f=e.target.closest?.('#site-loc')", HTML)

    def test_site_so_aceita_nossos_polos(self):
        self.assertIn('if(!poles.includes(v.polo)){notice="Selecione um dos nossos polos.";break;}', HTML)


class DocumentoObrigatorio(unittest.TestCase):
    def test_identificacao_obrigatoria(self):
        self.assertIn('obrigatório para gerar o RGM', HTML)
        self.assertIn('if(v.idDoc!=="chat"||', HTML)
        self.assertNotIn('O candidato enviará o documento depois da matrícula', HTML)
        self.assertIn('id==="enroll"&&!(l.portal?.dataOk&&l.portal?.docsOk)', HTML)

    def test_candidato_envia_foto_quando_pedem(self):
        self.assertIn('media:{tipo:"foto",conteudo:"Foto do RG (frente e verso)', HTML)
        self.assertIn('aluno_envia_documento:20', HTML)


if __name__ == '__main__':
    unittest.main()
