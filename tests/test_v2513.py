"""V25.13: Site de inscrição simulado; ações de plataforma só pelo site/portal."""
import re
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / '03_simulacoes_completas.html').read_text(encoding='utf-8')


class SiteInscricao(unittest.TestCase):
    def test_aba_e_etapas(self):
        self.assertIn("['Conversa','Inscrição','Portal','SIAA','Tarefas','Notas','Timeline','Chamadas','Keeps']", HTML)
        for txt in ('cursos encontrados', 'Inscreva-se', 'Selecione um polo', 'Ver condição especial', '${esc(plan.chargeLabel)}',
                    'Selecione uma forma de ingresso', 'Treineiro?', 'Continuar inscrição', 'Dados pessoais', 'Ambiente seguro',
                    'Finalizar inscrição', 'Resumindo a inscrição', 'Minhas inscrições', 'Acompanhar inscrição',
                    '1. Processo Seletivo', '2. Matrícula', 'Valor da inscrição:</b> Isento', 'Fique atento à sua prova!',
                    'Acessar prova', 'o link da prova expira em 30 minutos'):  # V25.15: prazo real (antes "48h")
            self.assertIn(txt, HTML, txt)

    def test_acoes_de_plataforma_fora_dos_botoes_rapidos(self):
        m = re.search(r"const PLATFORM_OPS=\[([^\]]+)\]", HTML)
        ops = set(re.findall(r"'([\w-]+)'", m.group(1)))
        self.assertEqual(ops, {'register', 'proof', 'analysis', 'result', 'essay', 'bill', 'verify-payment', 'payment', 'enroll'})
        self.assertIn("actions.filter(([id])=>!PLATFORM_OPS.includes(id)&&!['support','resolve'].includes(id))", HTML)
        self.assertIn('notice=PLATFORM_OPS.includes(id)?"Essa ação é feita no Site de inscrição', HTML)
        self.assertIn("slashModels.filter(x=>!PLATFORM_OPS.includes(x[0]))", HTML)
        self.assertIn("PLATFORM_OPS.includes(model[0])?", HTML)

    def test_inscricao_confere_dados_do_formulario(self):
        for campo in ('"nome"', '"CPF"', '"data de nascimento"', '"e-mail"', '"telefone"'):
            self.assertIn(campo, HTML)
        self.assertIn('const r=perform(s,l,"register");', HTML)
        self.assertIn('@email.test', HTML)  # e-mail fictício em domínio reservado

    def test_prova_vai_pelo_link_na_conversa(self):
        self.assertIn("text.includes(ins.proofLink)", HTML)
        self.assertIn("sendResource(l._resText||'Sua prova (simulada)", HTML)
        self.assertIn("sendResource(l._resText||'Segue o link simulado da redação", HTML)


if __name__ == '__main__':
    unittest.main()
