"""V25.16: correção (não se aplica, erros críticos, sinais do candidato) e realismo do candidato IA."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ai_service  # noqa: E402

HTML = (ROOT / '03_simulacoes_completas.html').read_text(encoding='utf-8')
EVAL_PROMPT = (ROOT / 'prompts' / 'avaliador.md').read_text(encoding='utf-8')
CAND_PROMPT = (ROOT / 'prompts' / 'candidato.md').read_text(encoding='utf-8')


def raw_eval(aplica=None, erros=None):
    aplica = aplica or {}
    return {'criterios': [{'criterio': n, 'aplica': aplica.get(n, True), 'nota': 7, 'justificativa': 'j', 'evidencia': 'Sem evidência', 'melhoria': 'm'}
                          for n in ai_service.CRITERIA],
            'pontos_positivos': [], 'pontos_negativos': [], 'resumo': 'r', 'conversao_possivel': False,
            'mensagens_a_melhorar': [], 'mensagens_exemplares': [], 'erros_criticos': erros or []}


class Correcao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.svc = ai_service.AIService(Path(cls.tmp.name) / 'ai.sqlite')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_esquema_exige_aplica_e_erros_criticos(self):
        item = ai_service.EVAL_SCHEMA['properties']['criterios']['items']
        self.assertIn('aplica', item['required'])
        self.assertIn('erros_criticos', ai_service.EVAL_SCHEMA['required'])

    def test_nao_se_aplica_respeita_criterios_obrigatorios(self):
        ev = self.svc._validate_eval(raw_eval({'Contorno de objeções': False, 'Comunicação e oratória': False}), 'x', 'oi')
        by = {c['name']: c for c in ev['criteria']}
        self.assertFalse(by['Contorno de objeções']['applies'])
        self.assertTrue(by['Comunicação e oratória']['applies'])  # sempre se aplica

    def test_erro_critico_exige_trecho_do_consultor(self):
        erros = [{'tipo': 'promessa_sem_respaldo', 'trecho': 'o valor nunca muda até o fim', 'explicacao': 'e'},
                 {'tipo': 'informacao_incorreta', 'trecho': 'frase que o consultor não escreveu', 'explicacao': 'e'},
                 {'tipo': 'tipo_inexistente', 'trecho': 'o valor nunca muda', 'explicacao': 'e'}]
        ev = self.svc._validate_eval(raw_eval(erros=erros), 'x', 'Olá! O valor nunca muda até o fim do curso.')
        self.assertEqual([e['type'] for e in ev['criticalErrors']], ['promessa_sem_respaldo'])
        self.assertEqual(ev['criticalDiscarded'], 1)

    def test_erro_critico_exige_trecho_inteiro_da_mesma_mensagem(self):
        start = 'Confira as condições simuladas desta oferta.'
        errors = [
            {'tipo': 'promessa_sem_respaldo', 'trecho': start + ' O valor nunca muda.', 'explicacao': 'e'},
            {'tipo': 'promessa_sem_respaldo', 'trecho': 'Tem reajuste conforme o contrato.', 'explicacao': 'e'},
        ]
        messages = [start + ' Tem reajuste', 'conforme o contrato.']
        ev = self.svc._validate_eval(raw_eval(erros=errors), messages, messages)
        self.assertFalse(ev['criticalErrors'])
        self.assertEqual(ev['criticalDiscarded'], 2)

    def test_erro_critico_separa_modelo_recurso_e_texto_do_consultor(self):
        body = {'transcript': [
            {'by': 'client', 'text': 'O valor nunca muda.'},
            {'by': 'consultant', 'kind': 'hsm', 'text': 'A aprovação é garantida.'},
            {'by': 'consultant', 'kind': 'resource', 'text': 'Você jamais pagará reajuste.'},
            {'by': 'consultant', 'kind': 'resource', 'authored': True, 'text': 'Não tem reajuste. Segue o link.'},
        ]}
        errors = [{'tipo': 'promessa_sem_respaldo', 'trecho': t, 'explicacao': 'e'} for t in (
            'O valor nunca muda.', 'A aprovação é garantida.', 'Você jamais pagará reajuste.', 'não tem reajuste.',
        )]
        _, conversation, authored = self.svc._eval_messages(body)
        ev = self.svc._validate_eval(raw_eval(erros=errors), conversation, authored)
        self.assertEqual(['Não tem reajuste.'], [item['excerpt'] for item in ev['criticalErrors']])
        self.assertEqual(ev['criticalDiscarded'], 3)

    def test_mock_eval_devolve_campos_novos(self):
        body = {'transcript': [{'by': 'consultant', 'text': 'Oi! O valor nunca muda.'}]}
        raw = ai_service.mock_eval(body)
        self.assertTrue(all('aplica' in c for c in raw['criterios']))
        self.assertEqual(raw['erros_criticos'][0]['tipo'], 'promessa_sem_respaldo')

    def test_prompt_do_avaliador(self):
        for k in ('`aplica`', '`erros_criticos`', 'sinais_do_candidato', 'Na dúvida, não é crítico'):
            self.assertIn(k, EVAL_PROMPT)

    def test_frontend_media_so_dos_criterios_que_se_aplicam_e_teto(self):
        self.assertIn('ev.criteria.filter(c=>c.applies!==false)', HTML)
        self.assertIn('if(ev.criticalErrors?.length){q=Math.min(q,5);', HTML)
        self.assertIn('applies:g.ai.criteria[i]?.applies!==false', HTML)
        self.assertIn('criticalErrors:clone(g.ai?.criticalErrors||[])', HTML)
        self.assertIn('não se aplicou neste caso; fica fora da média', HTML)


class Realismo(unittest.TestCase):
    def test_dia_e_agenda(self):
        self.assertEqual(ai_service.day_of(0), 0)
        self.assertEqual(ai_service.day_of(15 * 60), 1)  # 09:00 + 15h = 00:00 do dia seguinte
        p = {'rotina': 'Trabalha 8h às 17h.'}
        self.assertEqual(ai_service.agenda(p, '10:00'), 'trabalho')
        self.assertEqual(ai_service.agenda(p, '12:30'), 'livre')  # almoço
        self.assertEqual(ai_service.agenda(p, '19:00'), 'livre')
        self.assertEqual(ai_service.agenda(p, '23:30'), 'noite')
        self.assertEqual(ai_service.minutes_until('23:00', 7 * 60), 480)

    def test_preco_por_perfil_e_camadas(self):
        self.assertEqual(ai_service.PRICE_TURNS['resistente_preco'], 0)
        self.assertGreater(ai_service.PRICE_TURNS['pouco_comunicativo'], ai_service.PRICE_TURNS['objetivo'])
        self.assertIn('indeciso', ai_service.LAYERS)
        self.assertEqual(set(ai_service.FACTOR_TEXT), {'conjuge', 'salario', 'concorrente'})

    def test_mock_candidato_conta_imprevisto(self):
        self.assertIn("if 'incidente' in trig:", (ROOT / 'ai_service.py').read_text(encoding='utf-8'))

    def test_prompt_do_candidato(self):
        for k in ('dados_pessoais', 'Rotina', 'preocupacao_por_tras_da_objecao', 'Imprevistos', 'Outro dia'):
            self.assertIn(k, CAND_PROMPT)

    def test_frontend_envia_perfil_e_realismo(self):
        self.assertIn('return {profile:candProfile(l),realism:realismBrief(l),...aiIdent(s),', HTML)
        self.assertIn('return {realism:{eventos:(realismOf(l).eventos||[]).slice(-12)},...aiIdent(s),', HTML)

    def test_frontend_imprevistos(self):
        for k in ('function formSpam(s,l,t)', 'function proofLinkFail(s,l)', 'function payFail(s,l,t,ai)', 'function rgPhotoText(s,l)',
                  'function cpfTypo(l)', 'function releaseHold(s,l,t,auto)', 'realismTick(s,l);'):
            self.assertIn(k, HTML)
        # trava de segurança: imprevisto pendente se resolve sozinho depois de 2 horas simuladas
        self.assertIn('s.clock-r.hold.at>=120', HTML)
        # formulário retido não pode ser marcado como preenchido pela IA
        self.assertIn("preencher_formulario:()=>{if(!o.formSent||o.data||l.realism?.hold?.kind==='form')return false;", HTML)
        # foto ilegível não conta como documento de identificação
        self.assertIn('&&!/ilegiv|borrad/.test(docText(m));', HTML)

    def test_frontend_fatores_e_reputacao_offline(self):
        self.assertIn("else if(offlineFactor(s,l,t)){}else{", HTML)
        self.assertIn('l.realism?.pendKind&&factorAnswer(s,l,text,t))return;', HTML)
        self.assertIn("if(sent?.by==='consultant')realismOnConsultant(s,l,text);", HTML)


if __name__ == '__main__':
    unittest.main()
