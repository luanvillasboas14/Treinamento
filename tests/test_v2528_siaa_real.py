"""V25.28: telas do SIAA como no sistema real (consulta por CPF e cadastro em campanhas), só com dados fictícios."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')


class ConsultaPorCpf(unittest.TestCase):
    def test_colunas_da_tela_real(self):
        cols = re.search(r'const SIAA_CPF_COLS=(\[.*?\]);', HTML).group(1)
        for c in ('Seq. Vest', 'Etapa', 'Dt. Prova', 'Inscricao Crm.', 'Curso Aprovado', 'Curso Solicitado', 'Metodologia',
                  'Situacao', 'Dt. Pagto.', 'Dt. Aceite Termo', 'Matric. Isenta', 'Nota Enem', 'Polo', 'Cupom', 'Campanha', 'Nome Consultor'):
            self.assertIn(f'"{c}"', cols)

    def test_filtra_pelo_vestibular(self):
        self.assertIn('rows=found?siaaRows(s,l).filter(r=>r.vest===vest):[]', HTML)
        self.assertIn('<label>Vestibular<select name="vest">', HTML)

    def test_metodologia_e_polo_no_formato_do_siaa(self):
        self.assertIn("metodo:ins.mode==='Semipresencial'?'Semipresencial':'Novo EAD'", HTML)
        self.assertIn('"Barra Funda":50', HTML)


class CadastroEmCampanhas(unittest.TestCase):
    def test_selecao_do_polo_e_cota(self):
        self.assertIn('<h3 id="siaa-polo-t">Seleção do Polo</h3>', HTML)
        self.assertIn('case "siaa-polo"', HTML)
        self.assertIn('<b>COTA UTILIZADA:</b> ${cota.used} / ${cota.total}', HTML)
        self.assertIn('<p><b>COTA ESGOTADA!</b></p>', HTML)
        self.assertIn('2924:[7,7]', HTML)  # 20% esgotada no polo

    def test_substituicao_de_campanha(self):
        self.assertIn('Deseja substituir?!', HTML)
        self.assertIn("const SIAA_SUB_OBS='Desativação realizada via substituição de campanha em WFINMAN43';", HTML)
        self.assertIn('"Desativado com Sucesso !","Adicionado com Sucesso !"', HTML)
        self.assertIn('Candidato já cadastrado nessa campanha. Altere o status do candidato no campo Ativo na tabela abaixo.', HTML)

    def test_ativo_controla_a_campanha_da_correcao(self):
        self.assertIn('data-siaa-ativo=', HTML)
        self.assertIn('if(S.campanha===id){S.campanha=null;', HTML)

    def test_lista_de_candidatos_e_ficticia(self):
        bloco = HTML[HTML.index('// V25.28 · Telas reais do SIAA'):HTML.index('function siaaCamps(S)')]
        self.assertEqual(re.findall(r'\d{3}\.\d{3}\.\d{3}-\d{2}', bloco), [])
        self.assertIn('const SIAA_ROSTER=[', bloco)


if __name__ == '__main__':
    unittest.main()
