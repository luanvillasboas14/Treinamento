"""V25.19: complemento da troca para "primeira mensalidade" (sem alterar tests/test_primeira_mensalidade.py)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ai_service

ANTIGO = re.compile(r"taxa de (?:matr[ií]cula|inscri[cç][aã]o)", re.IGNORECASE)


class PrimeiraMensalidadeComplemento(unittest.TestCase):
    def test_supervisor_sem_nome_antigo(self):
        self.assertEqual(ANTIGO.findall((ROOT / 'supervisor.html').read_text(encoding='utf-8')), [])

    def test_exemplo_usa_primeira_mensalidade(self):
        texto = (ROOT / 'conhecimento' / 'exemplos_conversas.json').read_text(encoding='utf-8')
        self.assertIn('A primeira mensalidade de R$ 49 pode ser paga por Pix', texto)
        self.assertNotIn('A taxa de R$ 49', texto)

    def test_resposta_com_primeira_mensalidade_conta_como_respondida(self):
        rx = ai_service.TOPIC_ANSWER['taxa']
        self.assertTrue(re.search(rx, ai_service.norm('A primeira mensalidade é de R$ 49, paga na hora.')))
        self.assertTrue(re.search(rx, ai_service.norm('a taxa de matrícula é R$ 49')))  # candidato/consultor ainda podem citar o nome antigo


if __name__ == '__main__':
    unittest.main()
