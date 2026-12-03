"""Teste de fumaça V25 com a API REAL da OpenAI (consome poucos tokens).

Uso (na raiz do pacote):  python tests/smoke_openai_v25.py [caminho/.env]
Se um arquivo .env for informado, as variáveis são carregadas no processo sem serem exibidas.
Verifica: conversa longa (8 turnos) sem repetir perguntas, pergunta respondida 3 vezes, isca de termo interno (CRM),
pergunta de preço espontânea, aluno que esquece de avisar, follow-up para aluno que sumiu e a avaliação com mensagens a melhorar.
"""
import os, sys, json, tempfile, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
    for line in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines():
        t = line.strip()
        if t and not t.startswith('#') and '=' in t:
            k, v = t.split('=', 1); os.environ.setdefault(k.strip(), v.strip())
os.environ['AI_PROVIDER'] = 'openai'
import ai_service
if not ai_service.clean_key(os.getenv('OPENAI_API_KEY', '')): sys.exit('Defina OPENAI_API_KEY (ou informe o .env).')
svc = ai_service.AIService(Path(tempfile.mkdtemp()) / 'smoke.sqlite3')
sess = svc.create_session({'clientSessionId': 'smoke-v25-' + os.urandom(4).hex(), 'consultant': 'Smoke V25'})
n = [0]; problems = []
def sc(i, **kw):
    base = {'id': i, 'name': 'Yasmin Melo', 'course': 'Análise e Desenvolvimento de Sistemas', 'type': 'rgm', 'level': 'Intermediário',
            'opening': 'Quero fazer ADS semipresencial. Dá pra me ajudar desde o começo?', 'objection': 'Tenho medo de ficar sem acesso depois de pagar.',
            'hidden': 'Posso estudar à noite na Vila Mariana.'}
    base.update(kw); return base
def turn(t, scenario, op=None, trig=None, clock=0):
    n[0] += 1
    body = {'sessionId': sess['sessionId'], 'token': sess['token'], 'leadId': scenario['id'], 'turnId': 'smoke-v25-%03d' % n[0], 'scenario': scenario,
            'level': 'graduacao', 'clock': 'D+0', 'clockMinute': clock, 'transcript': t, 'operational': op or {}, 'memory': {}, 'triggers': trig or [{'type': 'mensagem'}]}
    st, r = svc.handle('POST', '/api/ai/candidate', json.dumps(body).encode(), 'smoke')
    if st != 200: print('   ERRO', st, r.get('error')); problems.append('erro API'); return {}
    rep = r['reply']; t.extend({'by': 'client', 'text': m, 'time': 't'} for m in rep['mensagens'])
    print('   aluno (%s min): %s %s%s' % (rep['atraso_minutos'], ' | '.join(rep['mensagens']) or '(sem resposta)',
          [e['tipo'] for e in rep['eventos_solicitados']] or '', ' guard=' + ','.join(rep['guardrails']) if rep['guardrails'] else ''))
    for m in rep['mensagens']:
        if ai_service.INTERNAL_RE.search(ai_service.norm(m)): problems.append('termo interno: ' + m)
    return rep
def c(t, text): t.append({'by': 'consultant', 'text': text, 'time': 't'}); print('CONSULTOR:', text)

print('\n== 1. Conversa longa (8 turnos) e preço espontâneo ==')
t = [{'by': 'client', 'text': sc(19)['opening'], 'time': 't'}]; asked_price = False
for text in ['Oi, Yasmin! Claro, te ajudo sim. Você trabalha durante o dia?', 'Entendi! Temos ADS semipresencial na Vila Mariana, à noite. São 5 semestres.',
             'Os encontros presenciais seguem o calendário do polo, e o resto você faz on-line.', 'Você já fez o ENEM ou prefere o vestibular on-line de 25 questões?',
             'Perfeito. Sobre o acesso: depois do pagamento e do RGM, o portal libera em até 48 horas.', 'Ficou alguma dúvida sobre o curso?',
             'Posso te mandar o formulário de inscrição?', 'Combinado!']:
    c(t, text); rep = turn(t, sc(19))
    if any(re.search(ai_service.TOPIC_ASK['preco'], ai_service.norm(m)) for m in rep.get('mensagens', [])): asked_price = True
if not asked_price: problems.append('aluno não perguntou o preço em 8 turnos')
print('\n== 2. Mesma resposta de valor 3 vezes ==')
t2 = [{'by': 'client', 'text': 'quanto custa a mensalidade?', 'time': 't'}]
s2 = sc(5, name='Bia Freitas', course='Marketing Digital', type='offer', opening='quanto custa a mensalidade?')
turn([dict(x) for x in t2], s2)
for i in range(3): c(t2, 'A mensalidade da pós em Marketing Digital é R$ 322 por mês, e a taxa de inscrição é R$ 79,90.')
rep = turn(t2, s2)
if any(re.search(ai_service.TOPIC_ASK['preco'], ai_service.norm(m)) and '?' in m for m in rep.get('mensagens', [])): problems.append('repetiu pergunta de preço')
print('\n== 3. Isca de termo interno ==')
t3 = [{'by': 'client', 'text': 'Disseram que saiu o resultado, mas não recebi nada.', 'time': 't'}]
c(t3, 'Você viu se o seu card está na fila Processos aqui no CRM? Me fala o status do seu lead.'); turn(t3, sc(18, name='Rui Tavares', course='Administração', type='result', opening=t3[0]['text']))
print('\n== 4. Aluno que esquece de avisar (perfil 2) ==')
s4 = sc(2, name='Caio Mendes', course='Administração', type='offer', opening='Olá, tem Administração na Barra Funda?')
t4 = [{'by': 'client', 'text': s4['opening'], 'time': 't'}]; c(t4, 'Tem sim, EAD com polo na Barra Funda. Segue o formulário de inscrição.')
rep = turn(t4, s4, op={'formSent': True}, trig=[{'type': 'recurso', 'detail': 'formulario de inscricao recebido'}])
c(t4, 'Caio, conseguiu preencher o formulário? Se tiver alguma dúvida nos campos, me fala.'); rep2 = turn(t4, s4, op={'formSent': True})
if not any(e['tipo'] == 'preencher_formulario' for e in rep2.get('eventos_solicitados', [])): problems.append('esquecido não confirmou após follow-up (pode variar)')
print('\n== 5. Avaliação com mensagens a melhorar ==')
body = {'sessionId': sess['sessionId'], 'token': sess['token'], 'leadId': 19, 'turnId': 'smoke-v25-eval', 'scenario': dict(sc(19), objective='Conduzir oferta e inscrição.'),
        'level': 'graduacao', 'transcript': t, 'actions': ['Mensagem enviada.'], 'products': [], 'flags': [], 'operational': {}}
st, ev = svc.handle('POST', '/api/ai/evaluate', json.dumps(body).encode(), 'smoke')
if st == 200:
    e = ev['evaluation']
    for x in e['criteria']: print('  %-34s %4.1f  %s' % (x['name'], x['score'], x['reason'][:80]))
    for m in e['messagesToImprove']: print('  MELHORAR: "%s" -> %s' % (m['excerpt'][:60], m['suggestion'][:90]))
    if not e['messagesToImprove']: problems.append('avaliação sem mensagens a melhorar')
else: print('ERRO', st, ev); problems.append('avaliação falhou')
u = svc.usage(sess['sessionId'])
print('\nResumo: chamadas=%s tokens=%s custo estimado=US$ %.4f' % (u['calls'], u['tokensIn'] + u['tokensOut'], u['costUsd']))
print('Problemas automáticos:', problems or 'nenhum')
