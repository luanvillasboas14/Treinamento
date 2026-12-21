import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import central, ai_service


class ModeloLuna(unittest.TestCase):
    def tearDown(self):
        central._transporte = None

    def test_central_usa_so_o_modelo_luna(self):
        vistos = []

        def falso(payload):
            vistos.append(payload['model'])
            return {'choices': [{'message': {'content': '{"a":"ok"}'}}], 'usage': {}}
        central._transporte = falso
        os.environ['OPENAI_MODEL'] = 'gpt-4.1-mini'
        cfg = ai_service.Config()
        cfg.provider = 'openai'
        cfg.api_key = 'sk-teste-falso'
        central._ia_chamar(cfg, 'teste', {'type': 'object', 'additionalProperties': False, 'required': ['a'], 'properties': {'a': {'type': 'string'}}}, 'sistema', 'usuario', 50)
        self.assertEqual(vistos, [central.MODELO_CENTRAL])
        self.assertEqual(central.MODELO_CENTRAL, 'gpt-6-luna')

    def test_script_de_pesquisa_nao_roda_com_openai(self):
        import subprocess
        p = subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts', 'pesquisar_grades.py'), '--fase', 'busca'], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('Bloqueado', p.stderr + p.stdout)


if __name__ == '__main__':
    unittest.main()