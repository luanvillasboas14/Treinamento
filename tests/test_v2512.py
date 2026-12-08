"""V25.12: Portal de Matrícula simulado (resultado, dados, documentos, plano financeiro e RGM)."""
import re
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / '03_simulacoes_completas.html').read_text(encoding='utf-8')


class PortalMatricula(unittest.TestCase):
    def test_aba_e_atalho(self):
        self.assertIn("['Conversa','Inscrição','Portal','SIAA','Tarefas','Notas','Timeline','Chamadas','Keeps']", HTML)
        self.assertIn("tab==='Portal'?portalPanel(s,l)", HTML)
        self.assertIn('Abrir o Portal de Matrícula', HTML)

    def test_etapas_do_portal_real(self):
        for txt in ('Digite o CPF do candidato', 'Confira e complete os dados', 'Envie os documentos necessários',
                    'Declaro que farei o upload do documento após a matrícula', 'Descontos de pontualidade',
                    'Aguardando Pagamento', 'Em Aberto', 'Recomendado', '48h para compensar', 'Gerar RGM'):
            self.assertIn(txt, HTML, txt)

    def test_botoes_usam_as_acoes_existentes(self):
        for op in ('result', 'verify-payment', 'payment', 'enroll', 'rgm'):
            self.assertIn(f"button('portal-op'", HTML)
            self.assertRegex(HTML, rf"button\('portal-op','[^']+','[^']*','{op}'\)")
        for op in ('proposal', 'authorize'):
            self.assertNotRegex(HTML, rf"button\('portal-op','[^']+','[^']*','{op}'\)")
        self.assertIn('<code>/aceite</code>', HTML)
        self.assertIn('notice=perform(s,l,"bill")', HTML)

    def test_rgm_exige_dados_e_documentos_no_portal(self):
        self.assertIn('id==="enroll"&&!(l.portal?.dataOk&&l.portal?.docsOk)', HTML)
        self.assertIn('matrícula efetivada sem conferir dados e documentos no Portal', HTML)

    def test_dados_ficticios(self):
        # CPF com dígito verificador trocado (inválido de propósito) e sem dados reais
        self.assertIn('${(d1+1)%10}${d2}', HTML)
        self.assertIn('(00) 90000-', HTML)
        self.assertIn('Rua Fictícia', HTML)
        self.assertIn('00000-', HTML)

    def test_pagamento_respeita_forma_escolhida(self):
        self.assertIn("const viaBoleto=l=>!isGrad(l)||l.payMethod==='boleto';", HTML)
        self.assertIn('l.payDue<=s.clock&&viaBoleto(l)', HTML)
        self.assertIn('if(viaBoleto(l)){o.boletoPaid=true', HTML)
        self.assertIn("(!isGrad(l)&&v.method!==\"boleto\")", HTML)
        # sem escolha no portal, o comportamento antigo continua (Pix na graduação, boleto na pós)
        self.assertIn("const pm=l.payMethod||(isGrad(l)?'pix':'boleto')", HTML)
        self.assertIn("PAY_LABEL[pm]+' · '+initial", HTML)

    def test_taxa_mantida(self):
        # 07/12: a cobrança inicial passou a se chamar primeira mensalidade (valor igual).
        self.assertIn('Primeira mensalidade', HTML)
        self.assertIn('fee:level==="Pós-graduação"?99:49', HTML)


def _cpf_ok(cpf):
    d = [int(c) for c in re.sub(r'\D', '', cpf)]
    for n in (9, 10):
        r = sum(x * (n + 1 - i) for i, x in enumerate(d[:n])) * 10 % 11
        if (0 if r == 10 else r) != d[n]:
            return False
    return True


class CpfFicticio(unittest.TestCase):
    def test_algoritmo_gera_cpf_invalido(self):
        # Reproduz fakeCpf em Python para várias sementes: nunca deve gerar um CPF válido.
        for seed in range(0, 10**9, 7919 * 1013):
            d = [int(c) for c in str(seed % 10**9).zfill(9)]
            dv = lambda a: (lambda r: 0 if r == 10 else r)(sum(x * (len(a) + 1 - i) for i, x in enumerate(a)) * 10 % 11)
            d1 = dv(d); d2 = dv(d + [d1])
            cpf = ''.join(map(str, d)) + str((d1 + 1) % 10) + str(d2)
            self.assertFalse(_cpf_ok(cpf), cpf)


if __name__ == '__main__':
    unittest.main()
