"""07/12: aberto pelo painel dcz (?painel=1), o simulador esconde a barra lateral decorativa do Bwipo."""
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "03_simulacoes_completas.html").read_text(encoding="utf-8")


class PainelSemBarra(unittest.TestCase):
    def test_parametro_painel_liga_o_modo_sem_barra(self):
        self.assertIn('has("painel"))document.documentElement.classList.add("no-rail")', HTML)
        self.assertLess(HTML.index('classList.add("no-rail")'), HTML.index('<nav class="rail"'))

    def test_sem_barra_o_conteudo_ocupa_a_largura(self):
        self.assertIn(".no-rail .rail{display:none}.no-rail main{margin-left:0}", HTML)


if __name__ == "__main__":
    unittest.main()
