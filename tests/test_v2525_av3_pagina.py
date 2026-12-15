import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
KB = json.loads((ROOT / 'conhecimento' / 'base_conhecimento.json').read_text(encoding='utf-8'))
PERFIS = (ROOT / 'conhecimento' / 'perfis_candidatos.json').read_text(encoding='utf-8')


class GradesEDuracao(unittest.TestCase):
    def test_grade_da_graduacao_tem_o_numero_de_semestres_da_duracao(self):
        for o in KB['catalogo']:
            m = re.match(r'(\d+) semestres', o.get('duracao', ''))
            if o.get('grade') and o['nivel'] == 'Graduação' and m:
                self.assertEqual(len(o['grade']), int(m.group(1)), o['curso'])

    def test_grades_nao_fixam_o_local_das_disciplinas(self):
        # A grade lista disciplinas; o polo de encontros é definido na inscrição.
        for o in KB['catalogo']:
            for p in o.get('grade') or []:
                for x in p['disciplinas']:
                    self.assertNotRegex(x, r'no (polo|campus)', o['curso'])
        gh = json.loads(re.search(r'gradeById=(\{.*?\});', HTML).group(1))
        self.assertNotRegex(json.dumps(gh, ensure_ascii=False), r'no (polo|campus)')

    def test_sem_grade_de_oferta_removida(self):
        gh = json.loads(re.search(r'gradeById=(\{.*?\});', HTML).group(1))
        for rid in ('2', '6', '12', '13', '28'):
            self.assertNotIn(rid, gh)

    def test_grade_da_pagina_igual_a_base(self):
        gh = json.loads(re.search(r'gradeById=(\{.*?\});', HTML).group(1))
        for o in KB['catalogo']:
            if o.get('grade') and str(o['id']) in gh:
                self.assertEqual(gh[str(o['id'])], o['grade'], o['curso'])


class PainelDeInformacoes(unittest.TestCase):
    def test_ref_info_igual_a_base(self):
        ref = json.loads(re.search(r'const REF_INFO=(\{.*?\});\n', HTML).group(1))
        ice = KB['informacoes_corretas_e_erradas']
        self.assertEqual(ref['corretas'], ice['corretas'])
        self.assertEqual(ref['erradas'], ice['erradas'])
        self.assertTrue(any('2.0 para egressos' in x for x in ice['erradas']))


class SiaaERgm(unittest.TestCase):
    def test_debito_e_matricula_anterior_sao_do_leo(self):
        self.assertIn("\n 16:{rgm:'SIM-RGM-0016'", HTML)
        self.assertNotIn("\n 7:{rgm:", HTML)
        self.assertNotIn("curso:'Pedagogia (EAD)'", HTML)

    def test_rgm_novo_nao_repete_rgm_antigo(self):
        self.assertIn("const SIAA_RGM=l=>'SIM-RGM-27'+", HTML)
        self.assertIn('o.rgm=SIAA_RGM(l);', HTML)

    def test_negacao_e_futuro_nao_contam_como_consulta(self):
        self.assertIn('const siaaOk=n=>SIAA_OK_RE.test(n)&&!SIAA_NOT_YET.test(n);', HTML)
        self.assertNotIn('SIAA_OK_RE.test(n)){l.eventDone', HTML)


class PaginaRobusta(unittest.TestCase):
    def test_catalogo_por_id(self):
        self.assertNotRegex(HTML, r'catalogSeed\[(?!\])')

    def test_ficha_nao_reaplica_fila_antiga(self):
        self.assertNotIn('<input type="hidden" name="stage" value=', HTML)
        self.assertIn('if(stage!==undefined&&stage!==stage0)changeStage', HTML)

    def test_janela_de_24h_vale_para_materiais(self):
        self.assertIn("includes(id)&&!windowOpen(l,s))return deny('A janela de 24h", HTML)

    def test_envio_cedo_demais_tem_mensagem_propria(self):
        self.assertIn('e?.code==="cedo_demais"', HTML)

    def test_persona_da_ana_sem_radiologia(self):
        self.assertNotIn('exames de imagem', PERFIS)


if __name__ == '__main__':
    unittest.main()
