"""V25.20: SIAA simulado — consulta por CPF (substitui o suporte), CAF (débitos e portador) e campanhas de bolsa."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ai_service

HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')


class AbaSiaa(unittest.TestCase):
    def test_aba_icone_e_painel(self):
        self.assertIn("'Portal','SIAA','Tarefas'", HTML)
        self.assertIn('SIAA:"🏛"', HTML)
        self.assertIn("tab==='SIAA'?siaaPanel(s,l)", HTML)
        for view in ('Consulta de Candidatos por CPF', 'Consulta Alunos - CAF', 'Cadastro de Candidatos em Campanhas', 'Identificação do candidato', 'COTA UTILIZADA'):
            self.assertIn(view, HTML)

    def test_entrada_pede_cpf_e_nao_polo(self):
        self.assertIn("if(!found)return `<div class=\"chat-extra siaa\"><div class=\"siaa-modal\"", HTML)
        # V25.28: a entrada do SIAA continua pedindo o CPF; a seleção do polo só aparece no cadastro em campanhas, como no sistema real.
        self.assertNotIn('siaaPolo', HTML)
        self.assertLess(HTML.index('Identificação do candidato'), HTML.index('Seleção do Polo'))

    def test_formularios_e_acoes(self):
        for form in ('siaa-cpf', 'siaa-caf', 'siaa-camp'):
            self.assertIn(f'case "{form}"', HTML)
            self.assertIn(f'id="{form}"', HTML)
        for action in ('siaa-view', 'siaa-caf-tab', 'siaa-clear'):
            self.assertIn(f'case "{action}"', HTML)

    def test_empresas_e_campanhas_reais(self):
        for emp in ('12 - GRADUAÇÃO EAD (CSED) (G-EAD)', '7 - CRUZEIRO DO SUL - PÓS EAD (UCSCV)'):
            self.assertIn(emp, HTML)
        for camp in ('{id:2924,', '{id:2926,', '{id:2928,', '{id:2929,'):
            self.assertIn(camp, HTML)
        self.assertIn("Balcão 1ª mens R$ 49 - 10%PS/5%DS - Grad EAD", HTML)
        # campanhas da pós são fictícias e assim identificadas
        self.assertEqual(len(re.findall(r"Pós EAD \(fictícia\)", HTML)), 3)


class SubstituiSuporte(unittest.TestCase):
    def test_sem_bloqueio_de_suporte_nos_cenarios(self):
        self.assertNotIn("if(s.type==='support'||s.type==='result'||[33,40].includes(s.id))l.ops.blocked=true;", HTML)
        self.assertIn("if(s.type==='support'||s.id===40)l.ops={formSent:true,data:true,registered:true};", HTML)
        self.assertNotIn("proposal:true,blocked:true}", HTML)

    def test_botoes_de_suporte_fora_das_acoes(self):
        self.assertNotIn('⚡ Ações operacionais', HTML)
        self.assertIn("button('portal-op','📤 Enviar RGM ao candidato','primary','rgm')", HTML)

    def test_rgm_localizado_no_siaa(self):
        self.assertIn("function siaaReveal", HTML)
        self.assertIn("Consulte o CPF no 🏛 SIAA para localizar o RGM", HTML)

    def test_refazer_inscricao_vira_flag(self):
        self.assertIn("const SIAA_REDO_FLAG='Pediu para refazer uma inscrição que já constava no SIAA'", HTML)

    def test_avaliacao_usa_siaa(self):
        self.assertIn("exec=(l.siaa?.cpfAt!=null?4:0)+(o.rgmSent?6:0)", HTML)
        self.assertIn("support:l.siaa?.cpfAt!=null", HTML)
        self.assertIn("result:l.debt?.portadorNamed!=null", HTML)


class Debitos(unittest.TestCase):
    def test_rui_tem_debito_com_portador(self):
        self.assertIn("18:{rgm:'SIM-RGM-1825'", HTML)
        self.assertIn("portadorCurto:'Recupera Cobranças'", HTML)
        self.assertIn("debtBlock:true", HTML)

    def test_resultado_com_erro_manda_consultar_caf(self):
        self.assertIn("Erro ao consultar o resultado: o sistema indica pendência financeira", HTML)
        self.assertIn("if(o.debtBlock)return [9,[10],", HTML)
        self.assertIn("settleDebt(s,l)", HTML)

    def test_ia_sabe_do_debito(self):
        r = ai_service.AIService._known_resources({'debtInformed': True, 'debtPortador': 'Recupera Cobranças'}, 'grad')
        self.assertTrue(any('Recupera Cobranças' in x for x in r))
        r = ai_service.AIService._known_resources({'debtInformed': True, 'debtPaid': True}, 'grad')
        self.assertTrue(any('regularizou' in x for x in r))
        self.assertFalse(any('portador' in x or 'regularização é feita' in x for x in r))


class CampanhaDeBolsa(unittest.TestCase):
    def test_flags_e_reclamacao(self):
        self.assertIn("Condições finais enviadas sem cadastrar a campanha de bolsa no SIAA", HTML)
        self.assertIn("Campanha de bolsa cadastrada no SIAA diferente da condição enviada", HTML)
        self.assertIn("const camp=campaignCheck(s,l,plan);o.campaignAtProposal=!camp;", HTML)
        self.assertIn("emit(s,l,CAMPAIGN_COMPLAINT[camp],15)", HTML)

    def test_proposta_pre_existente_ja_tem_campanha(self):
        self.assertIn("if(l.ops.proposal)siaaOf(l).campanha=isGrad(l)?2928:3101;", HTML)

    def test_ia_reclama_da_bolsa(self):
        r = ai_service.AIService._known_resources({'proposal': True, 'campaignIssue': 'missing'}, 'grad')
        self.assertTrue(any('bolsa prometida não aparece' in x for x in r))
        r = ai_service.AIService._known_resources({'proposal': True, 'authorized': True, 'campaignIssue': 'missing'}, 'grad')
        self.assertFalse(any('bolsa prometida' in x for x in r))


class TextosEDados(unittest.TestCase):
    def test_personas_sem_suporte_nos_casos_do_siaa(self):
        perfis = json.loads((ROOT / 'conhecimento' / 'perfis_candidatos.json').read_text(encoding='utf-8'))['perfis']
        for pid in ('17', '18', '23', '33', '40', '42'):
            texto = json.dumps(perfis[pid]['desfechos_possiveis'], ensure_ascii=False).lower()
            self.assertNotIn('suporte', texto, pid)

    def test_avaliador_conhece_o_siaa(self):
        texto = (ROOT / 'prompts' / 'avaliador.md').read_text(encoding='utf-8')
        self.assertIn('## V25.20 · SIAA', texto)
        self.assertIn('portador', texto)

    def test_sem_dados_reais(self):
        # o SIAA usa só CPF fictício gerado (fakeCpf) e RGMs SIM-RGM-xxxx
        bloco = HTML[HTML.index('// V25.20 · SIAA'):HTML.index('function siaaPanel')]
        self.assertEqual(re.findall(r'\d{3}\.\d{3}\.\d{3}-\d{2}', bloco), [])
        self.assertEqual(sorted(set(re.findall(r"rgm:'([^']+)'", bloco))), sorted(set(re.findall(r"rgm:'(SIM-RGM-\d{4})'", bloco))))


if __name__ == '__main__':
    unittest.main()
