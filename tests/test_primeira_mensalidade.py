"""07/12: a cobrança paga na matrícula se chama "primeira mensalidade", nunca "taxa de matrícula" nem "taxa de inscrição".

Os nomes antigos só aparecem na lista do que o consultor não deve falar e na regra do candidato.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARQUIVOS = [
    "03_simulacoes_completas.html", "ai_service.py", "prompts/candidato.md", "prompts/avaliador.md",
    "conhecimento/base_conhecimento.json", "conhecimento/exemplos_conversas.json",
]
PROIBIDO = "Chamar a cobrança inicial de taxa de inscrição ou taxa de matrícula (o nome certo é primeira mensalidade)."
REGRA_CANDIDATO = 'nunca diga "taxa de inscrição" nem "taxa de matrícula"'
ANTIGO = re.compile(r"taxa de (?:matr[ií]cula|inscri[cç][aã]o)", re.IGNORECASE)


class PrimeiraMensalidade(unittest.TestCase):
    def test_sem_nome_antigo_nas_mensagens(self):
        for nome in ARQUIVOS:
            texto = (ROOT / nome).read_text(encoding="utf-8").replace(PROIBIDO, "").replace(REGRA_CANDIDATO, "")
            with self.subTest(arquivo=nome):
                self.assertEqual(ANTIGO.findall(texto), [])

    def test_candidato_nao_diz_taxa(self):
        texto = (ROOT / "prompts" / "candidato.md").read_text(encoding="utf-8")
        self.assertIn('nunca diga "taxa de inscrição" nem "taxa de matrícula"', texto)

    def test_rotulo_da_cobranca(self):
        html = (ROOT / "03_simulacoes_completas.html").read_text(encoding="utf-8")
        self.assertIn("chargeLabel:'Primeira mensalidade'", html)
        self.assertNotIn("'Taxa de matrícula'", html)


if __name__ == "__main__":
    unittest.main()
