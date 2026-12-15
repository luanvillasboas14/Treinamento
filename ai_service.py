"""Serviço de IA da Avaliação 03 (Simulador Bwipo) — V25.

Somente biblioteca padrão. A chave da OpenAI fica no servidor (variável de ambiente)
e nunca é enviada ao navegador. O módulo:
  * interpreta o candidato (prompt de personagem + memória isolada por sessão/negócio);
  * mantém no servidor a memória estruturada de perguntas (pendente / parcial / respondida),
    o controle de objeções retomadas, a pergunta de preço, ações não avisadas e sumiço/follow-up;
  * avalia a qualidade comercial (segundo prompt, independente), incluindo mensagens a melhorar;
  * valida as respostas estruturadas (JSON Schema estrito + validação própria);
  * filtra eventos operacionais por pré-requisitos (o motor do navegador revalida);
  * bloqueia vocabulário interno (CRM, filas…), quebra de personagem e afirmações falsas;
  * persiste turnos, memórias e consumo em SQLite; evita duplicidade por turnId;
  * serializa chamadas por negócio; limita consumo por sessão e requisições por IP.
"""
import os, re, sys, json, time, hmac, hashlib, secrets, sqlite3, threading, unicodedata, socket, random
import urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = 'AV3-IA-2.3'

def _env(name, default=''):
    return os.getenv(name, default).strip()

def _float(name, default):
    try: return float(_env(name, str(default)))
    except ValueError: return default

def _int(name, default):
    try: return int(_env(name, str(default)))
    except ValueError: return default

def clean_key(raw):
    """Aceita a chave colada com prefixos comuns: 'OPENAI_API_KEY=sk-...', 'Bearer sk-...', aspas ou espaços."""
    k = (raw or '').strip().strip('"\'').strip()
    k = re.sub(r'^(\$env:)?OPENAI_API_KEY\s*[=:]\s*', '', k, flags=re.I).strip().strip('"\'').strip()
    k = re.sub(r'^Bearer\s+', '', k, flags=re.I)
    return ''.join(k.split())

class Config:
    def __init__(self):
        self.api_key = clean_key(_env('OPENAI_API_KEY'))
        self.model = _env('OPENAI_MODEL', 'gpt-4.1-mini')
        self.eval_model = _env('OPENAI_EVAL_MODEL') or self.model
        self.base_url = _env('OPENAI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')
        provider = _env('AI_PROVIDER').lower()
        self.provider = provider if provider in ('openai', 'mock', 'off') else ('openai' if self.api_key else 'off')
        if self.provider == 'openai' and not self.api_key: self.provider = 'off'
        self.timeout = _float('AI_TIMEOUT_SECONDS', 45)
        self.temperature = _env('OPENAI_TEMPERATURE')
        self.max_tokens_candidate = _int('AI_MAX_OUTPUT_TOKENS_CANDIDATE', 1400)
        self.max_tokens_eval = _int('AI_MAX_OUTPUT_TOKENS_EVAL', 5000)
        # V25.22: sem teto por padrão (0 = sem limite). Só limita se a variável for definida no ambiente.
        self.session_token_limit = _int('AI_SESSION_TOKEN_LIMIT', 0)
        self.session_call_limit = _int('AI_SESSION_CALL_LIMIT', 0)
        self.session_cost_limit = _float('AI_SESSION_COST_LIMIT_USD', 0)  # 0 = sem limite de custo
        self.price_in = _float('AI_PRICE_INPUT_PER_1M', 0.40)
        self.price_out = _float('AI_PRICE_OUTPUT_PER_1M', 1.60)
        self.access_code = _env('AI_ACCESS_CODE')
        self.rate_per_minute = _int('AI_RATE_LIMIT_PER_MINUTE', 120)
        self.price_after_turns = _int('AI_PRECO_APOS_RESPOSTAS', 2)
        self.kb_path = Path(_env('AI_KNOWLEDGE_PATH') or ROOT / 'conhecimento' / 'base_conhecimento.json')
        self.personas_path = Path(_env('AI_PERSONAS_PATH') or ROOT / 'conhecimento' / 'perfis_candidatos.json')
        self.examples_path = Path(_env('AI_EXAMPLES_PATH') or ROOT / 'conhecimento' / 'exemplos_conversas.json')
        self.prompt_candidate = Path(_env('AI_PROMPT_CANDIDATE') or ROOT / 'prompts' / 'candidato.md')
        self.prompt_eval = Path(_env('AI_PROMPT_EVALUATOR') or ROOT / 'prompts' / 'avaliador.md')

CRITERIA = ['Comunicação e oratória', 'Clareza nas explicações', 'Humanização dos atendimentos', 'Postura consultiva',
            'Contorno de objeções', 'Follow-up e recuperação de leads', 'Atenção aos detalhes', 'Condução e fechamento de vendas']
EVENTS = ['preencher_formulario', 'documentacao_incompleta', 'autorizar_matricula', 'realizar_pagamento', 'desistir',
          'retomar_interesse', 'aceitar_canal_academico', 'duvida_principal_resolvida', 'combinar_retorno', 'confirmar_recebimento_rgm',
          'concluir_prova', 'concluir_redacao']
FORGETTABLE = {'preencher_formulario', 'realizar_pagamento', 'concluir_prova', 'concluir_redacao'}
MOODS = ['receptivo', 'neutro', 'hesitante', 'desconfiado', 'irritado', 'entusiasmado', 'ansioso']
INTENTS = ['continuar', 'aceitar_proposta', 'pedir_desconto', 'comparar_concorrente', 'adiar', 'desistir', 'aguardar_retorno',
           'encerrar_satisfeito', 'sem_resposta']
TOPICS = ['preco', 'taxa', 'duracao', 'modalidade', 'polo', 'horario', 'inicio', 'prova', 'documentos', 'reconhecimento', 'grade',
          'pagamento', 'bolsa', 'acesso', 'resultado', 'outro']
TOPIC_LABEL = {'preco': 'valor/mensalidade', 'taxa': 'primeira mensalidade', 'duracao': 'duração do curso', 'modalidade': 'modalidade (EAD/semipresencial)',
               'polo': 'polo/local', 'horario': 'horário/turno/rotina', 'inicio': 'quando começa', 'prova': 'prova/vestibular/ENEM/redação',
               'documentos': 'documentos', 'reconhecimento': 'reconhecimento do curso', 'grade': 'grade/disciplinas', 'pagamento': 'pagamento/boleto/vencimento',
               'bolsa': 'bolsa/desconto/convênio', 'acesso': 'acesso ao portal/RGM', 'resultado': 'resultado do processo', 'outro': 'outro assunto'}
# Palavras que indicam o tema numa pergunta do candidato.
TOPIC_ASK = {
    'preco': r'((quanto|qnt|qto|qnto) (custa|fica|sai|e|eh|vai ficar|ta|tá)|valor|mensalidade|preco|parcela|r\$|caro|barat)',
    # V25.25: "primeira mensalidade" é tema próprio (taxa), não "preco" (ver topics_of).
    'taxa': r'(taxa|primeira mensalidade|1a mensalidade|inscricao (e|eh) paga|paga (pra|para) (se )?inscrever)',
    'duracao': r'((quanto|qnt|qto) tempo|duracao|(quantos|qnts) (anos|semestres|meses)|dura quanto|leva (pra|para) terminar|tempo de curso)',
    'modalidade': r'(\bead\b|semipresencial|presencial|online|on-line|a distancia)',
    'polo': r'(\bpolo|unidade|endereco|onde fica|perto de|campus)',
    'horario': r'(horario|turno|a noite|de manha|aula (ao vivo|em hora|todo dia)|hora marcada|rotina|conciliar)',
    'inicio': r'(quando (comeca|inicia|posso comecar)|inicio das aulas|proxima turma|ingresso)',
    'prova': r'(vestibular|prova|\benem\b|redacao)',
    'documentos': r'(documento|\brg\b|\bcpf\b|historico|diploma|comprovante de)',
    'reconhecimento': r'(reconhecid|\bmec\b|diploma (vale|e valido))',
    'grade': r'(grade|materias|disciplinas|o que (eu )?vou estudar)',
    'pagamento': r'(boleto|\bpix\b|cartao|como pago|vencimento|pagar)',
    'bolsa': r'(bolsa|desconto|convenio|promocao)',
    'acesso': r'(portal|acesso|senha|login|\brgm\b)',
    'resultado': r'(resultado|aprovad|reprovad|passei)',
}
# Indícios de que o consultor tratou do tema na resposta (não basta citar de passagem).
TOPIC_ANSWER = {
    'preco': r'(r\$\s?\d|\d+,\d{2}|\d+\s*reais|mensalidade (e|eh|fica|de|sai)|valor (e|eh|fica|de))',
    'taxa': r'(primeira mensalidade (e|eh|fica|de|sai)|taxa de (inscricao|matricula)|taxa (e|eh|fica|de))',
    'duracao': r'(\d+\s*(semestres|anos|meses)|(quatro|cinco|oito|dez|seis|nove|dois|tres) (semestres|anos|meses))',
    'modalidade': r'(\bead\b|semipresencial|a distancia|presencia)',
    'polo': r'(\bpolos?\b|unidade|campus|a definir|sera(o)? divulgad)',
    'horario': r'(flexivel|a noite|noturno|de manha|turno|horario|no seu tempo|ao vivo|gravad|a definir|sera(o)? divulgad)',
    'inicio': r'(comeca|inicio|ingresso|proxima turma|neste mes|mes que vem|fevereiro|turma de)',
    'prova': r'(vestibular|prova|\benem\b|redacao|25 questoes)',
    'documentos': r'(documento|\brg\b|\bcpf\b|diploma|historico|comprovante)',
    'reconhecimento': r'(\bmec\b|reconhec|e-mec)',
    'grade': r'(grade|disciplina|materia)',
    'pagamento': r'(boleto|\bpix\b|cartao|vencimento|pagamento)',
    'bolsa': r'(bolsa|desconto|convenio)',
    'acesso': r'(portal|acesso|48 horas|\brgm\b|login)',
    'resultado': r'(resultado|aprovad|reprovad|em analise)',
}
QUESTION_START = r'^(quanto|qual|quais|como|quando|onde|tem |vcs tem|voces tem|e o |e a |pode|da pra|consigo|precisa|preciso|sera que|eh |e )'
_str_list = {'type': 'array', 'items': {'type': 'string'}}
CANDIDATE_SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'required': ['mensagens', 'atraso_minutos', 'humor', 'interesse', 'intencao', 'duvidas_esclarecidas', 'objecoes_pendentes', 'compromissos',
                 'eventos_solicitados', 'perguntas_feitas', 'situacao_temas', 'anexos'],
    'properties': {
        'mensagens': _str_list, 'atraso_minutos': {'type': 'integer'}, 'humor': {'type': 'string', 'enum': MOODS},
        'interesse': {'type': 'integer'}, 'intencao': {'type': 'string', 'enum': INTENTS},
        'duvidas_esclarecidas': _str_list, 'objecoes_pendentes': _str_list, 'compromissos': _str_list,
        'eventos_solicitados': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['tipo', 'detalhe'],
                                'properties': {'tipo': {'type': 'string', 'enum': EVENTS}, 'detalhe': {'type': 'string'}}}},
        'perguntas_feitas': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['tema', 'texto'],
                             'properties': {'tema': {'type': 'string', 'enum': TOPICS}, 'texto': {'type': 'string'}}}},
        'situacao_temas': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['tema', 'situacao'],
                           'properties': {'tema': {'type': 'string', 'enum': TOPICS}, 'situacao': {'type': 'string', 'enum': ['respondida', 'parcial', 'nao_respondida']}}}},
        # V25.3: mídia de WhatsApp. Áudio: "conteudo" é a transcrição; foto/documento: descrição do que aparece; figurinha: o que ela expressa.
        'anexos': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['tipo', 'conteudo'],
                   'properties': {'tipo': {'type': 'string', 'enum': ['audio', 'foto', 'documento', 'figurinha']}, 'conteudo': {'type': 'string'}}}},
    }}
MEDIA_LABEL = {'audio': 'áudio', 'foto': 'foto', 'documento': 'documento', 'figurinha': 'figurinha'}
# V25.16 · critérios que sempre se aplicam (há conversa); os demais podem ficar "não se aplica" e saem da média.
ALWAYS_APPLY = {'Comunicação e oratória', 'Clareza nas explicações', 'Humanização dos atendimentos', 'Atenção aos detalhes'}
CRITICAL_TYPES = ['informacao_incorreta', 'promessa_sem_respaldo', 'preco_ou_condicao_inventada', 'oferta_indisponivel_como_disponivel',
                  'pressao_ou_desrespeito', 'pedido_de_senha_ou_dado_indevido']
CRITICAL_LABEL = {'informacao_incorreta': 'Informação incorreta', 'promessa_sem_respaldo': 'Promessa sem respaldo',
                  'preco_ou_condicao_inventada': 'Preço ou condição inventada', 'oferta_indisponivel_como_disponivel': 'Oferta indisponível apresentada como disponível',
                  'pressao_ou_desrespeito': 'Pressão ou desrespeito', 'pedido_de_senha_ou_dado_indevido': 'Pedido de senha ou dado indevido'}
# V25.16 · quando o candidato pergunta o preço por conta própria (número de respostas antes), por arquétipo.
PRICE_TURNS = {'resistente_preco': 0, 'apressado': 0, 'objetivo': 1, 'interessado': 2, 'desconfiado': 2, 'indeciso': 3, 'pouco_comunicativo': 4}
# V25.16 · preocupação por trás da objeção dita (só aparece se o consultor investigar).
LAYERS = {'resistente_preco': 'medo de começar e não conseguir pagar até o fim se a mensalidade subir',
          'desconfiado': 'já teve uma experiência ruim com um curso on-line e tem medo de cair em promessa que não se cumpre',
          'indeciso': 'insegurança de não dar conta dos estudos depois de muito tempo sem estudar',
          'interessado': 'receio de não conseguir conciliar o curso com o trabalho e a família',
          'apressado': 'precisa do diploma para uma promoção no trabalho e tem medo de atrasar',
          'objetivo': 'quer ter certeza de que o diploma EAD/semipresencial vale igual ao presencial',
          'pouco_comunicativo': 'vergonha de perguntar coisas básicas sobre como funciona o estudo a distância'}
FACTOR_TEXT = {
    'conjuge': 'Antes de autorizar, você precisa conversar em casa (com quem divide as contas com você). Diga isso com naturalidade e combine um retorno; só autorize num próximo contato, depois de conversar.',
    'salario': 'Antes de autorizar, conte que só consegue pagar a primeira cobrança depois que o salário cair (dia 5) e pergunte se dá para esperar ou como fica.',
    'concorrente': 'Antes de autorizar, conte que outra faculdade te ligou hoje oferecendo um valor menor e pergunte por que você deveria ficar com a Cruzeiro do Sul.'}
INCIDENT_TEXT = {
    'cpf_errado': 'Sem perceber, você digitou o CPF errado no formulário. Se o consultor disser que o CPF não foi encontrado ou pedir para conferir, peça desculpa e mande o certo.',
    'rg_ilegivel': 'A primeira foto do RG que você mandou saiu borrada (você não percebeu). Se o consultor reclamar, peça desculpa e diga que manda outra.'}
REPUTATION_ASK = 'Em algum momento natural desta resposta, pergunte sobre a reputação da faculdade (escolha UMA: se o curso é reconhecido pelo MEC, se o diploma vale igual ao presencial, ou se é verdade o que viu no Reclame Aqui). Faça isso só uma vez na conversa.'
REPUTATION_RE = re.compile(r'(\bmec\b|reclame|reconhecid|diploma (vale|e valido|tem validade)|nota (do|no) mec)')
EVAL_SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'required': ['criterios', 'pontos_positivos', 'pontos_negativos', 'resumo', 'conversao_possivel', 'mensagens_a_melhorar', 'mensagens_exemplares', 'erros_criticos'],
    'properties': {
        'criterios': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False,
                      'required': ['criterio', 'aplica', 'nota', 'justificativa', 'evidencia', 'melhoria'],
                      'properties': {'criterio': {'type': 'string', 'enum': CRITERIA}, 'aplica': {'type': 'boolean'}, 'nota': {'type': 'number'},
                                     'justificativa': {'type': 'string'}, 'evidencia': {'type': 'string'}, 'melhoria': {'type': 'string'}}}},
        'pontos_positivos': _str_list, 'pontos_negativos': _str_list, 'resumo': {'type': 'string'}, 'conversao_possivel': {'type': 'boolean'},
        'mensagens_a_melhorar': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['trecho', 'problema', 'criterio', 'sugestao'],
                                 'properties': {'trecho': {'type': 'string'}, 'problema': {'type': 'string'}, 'criterio': {'type': 'string', 'enum': CRITERIA}, 'sugestao': {'type': 'string'}}}},
        'mensagens_exemplares': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['trecho', 'motivo'],
                                 'properties': {'trecho': {'type': 'string'}, 'motivo': {'type': 'string'}}}},
        'erros_criticos': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['tipo', 'trecho', 'explicacao'],
                           'properties': {'tipo': {'type': 'string', 'enum': CRITICAL_TYPES}, 'trecho': {'type': 'string'}, 'explicacao': {'type': 'string'}}}},
    }}

class AIError(Exception):
    def __init__(self, status, code, message, retryable=False):
        super().__init__(message); self.status = status; self.code = code; self.message = message; self.retryable = retryable

def norm(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFD', str(s or '').casefold()) if not unicodedata.combining(c)).split())

def clip(s, n):
    s = str(s or '')
    return s if len(s) <= n else s[:n] + '…'

def safe_text(s, n=2000):
    """Texto vindo do navegador: limita tamanho e neutraliza delimitadores usados no prompt."""
    return clip(str(s or '').replace('<', '‹').replace('>', '›'), n)

def one_line(s):
    """V25.25: neutraliza quebras de linha de uma mensagem formatada como linha de transcrição."""
    return re.sub(r'\r\n|\r|\n| | |\x85', ' ⏎ ', str(s or ''))

def quoted_excerpt(value, messages):
    """Localiza todo o trecho em uma única mensagem e devolve a grafia original."""
    if not isinstance(value, str):
        return None
    quote = value.strip().strip('"“”\'').strip()
    if not quote or len(quote) > 1500:
        return None
    pattern = r'\s+'.join(re.escape(word) for word in quote.split())
    if quote[0].isalnum():
        pattern = r'(?<!\w)' + pattern
    if quote[-1].isalnum():
        pattern += r'(?!\w)'
    if isinstance(messages, str):
        messages = messages.splitlines()
    regex = re.compile(pattern, re.IGNORECASE)
    for message in messages:
        match = regex.search(message)
        if match:
            return match.group()
    return None

def consultant_authored(message):
    return (message.get('by') == 'consultant' and message.get('kind') != 'hsm'
            and (message.get('kind') != 'resource' or message.get('authored') is True))

def evaluation_price_reference(value):
    if not isinstance(value, dict) or type(value.get('offerId')) is not int:
        return None
    commercial = value.get('commercial')
    if not isinstance(commercial, dict):
        commercial = {}
    reference = {'oferta': value['offerId'], 'fonte': 'cadastro Bwipo' if commercial else 'catálogo de simulação'}
    for key, label in (
        ('course', 'curso'), ('mode', 'modalidade'), ('location', 'polo_ou_campus'),
        ('duration', 'duracao'), ('cohort', 'turma'), ('chargeLabel', 'rotulo_da_cobranca_inicial'),
    ):
        if isinstance(value.get(key), str) and value[key]:
            reference[label] = safe_text(value[key], 120)
    if type(value.get('year')) is int:
        reference['ano_da_turma'] = value['year']
    first_due = value.get('firstDue')
    if isinstance(first_due, str) and not commercial.get('parcelas'):
        reference['vencimento_da_mensalidade_no_exercicio'] = safe_text(first_due, 20)
    for key, label in (('monthly', 'mensalidade_de_referencia'), ('fee', 'cobranca_inicial')):
        number = value.get(key)
        reference[label] = number if type(number) in (int, float) and 0 <= number < 1_000_000 else 'a consultar'
    option = value.get('priceOption')
    if isinstance(option, dict) and option.get('label'):
        reference['condicao_selecionada'] = safe_text(option['label'], 120)
        percent = option.get('percent')
        if type(percent) is int and 0 <= percent <= 100:
            reference['desconto_percentual'] = percent
    if commercial:
        base = commercial.get('base')
        if type(base) in (int, float) and 0 <= base < 1_000_000:
            reference['preco_base'] = base
        reference['cota'] = safe_text(commercial.get('cota'), 120)
        installments = commercial.get('parcelas')
        if type(installments) is int and 0 < installments <= 100:
            reference['parcelas_anunciadas'] = installments
    return reference

def tokens(s):
    return {w for w in re.findall(r'[a-z0-9]+', norm(s)) if len(w) > 2}

def similar(a, b):
    ta, tb = tokens(a), tokens(b)
    return len(ta & tb) / max(1, len(ta | tb)) if ta and tb else 0.0

# V25.9: temas que, explicados pelo consultor em qualquer ponto da conversa, não devem voltar como pergunta.
FACT_TOPICS = ('preco', 'taxa', 'duracao', 'reconhecimento')
HINT_TOPICS = ('preco', 'taxa', 'duracao', 'reconhecimento', 'inicio', 'polo', 'horario', 'documentos', 'pagamento', 'bolsa', 'acesso')
def local_of(o):
    """V25.9: Local de referência da oferta, com o polo da turma para semipresencial."""
    if o.get('modalidade') == 'EAD': return 'todos os polos (o aluno escolhe)'
    if o.get('modalidade') == 'Semipresencial': return 'polo da turma (encontros presenciais obrigatórios a partir do 2º semestre)'
    return o.get('polo') or '-'

def explained_topics(transcript, table=None):
    """Temas que o consultor já explicou na conversa (antes ou depois da pergunta do aluno)."""
    cons = [norm(m.get('text')) for m in (transcript or []) if m.get('by') == 'consultant']
    return {t for t in (table or HINT_TOPICS) if any(re.search(TOPIC_ANSWER[t], c) for c in cons)}

def is_question(text):
    n = norm(text)
    return '?' in text or bool(re.search(QUESTION_START, n))

FIRST_FEE_RE = re.compile(r'\b(primeira|1a) mensalidade\b')
# V25.25: com "primeira mensalidade" na frase, só conta como "preco" se sobrar uma palavra de preço própria.
PRICE_WORD_RE = re.compile(r'(valor|mensalidade|preco|parcela|r\$|caro|barat)')
# V25.25: objeção ou pedido de condição (caro, desconto, bolsa, até quando, parcelamento) não é pergunta repetida.
CONDITION_ASK_RE = re.compile(r'(\bcaro\b|\bcara demais\b|desconto|\bbolsa|ate quando|parcel)')

def topics_of(text, table=TOPIC_ASK):
    n = norm(text)
    found = [t for t, rx in table.items() if re.search(rx, n)]
    if table is TOPIC_ASK and 'preco' in found and FIRST_FEE_RE.search(n) and not PRICE_WORD_RE.search(FIRST_FEE_RE.sub(' ', n)):
        found.remove('preco')
    return found

LEAK_RE = re.compile(r'(gabarito|pontua[cç][aã]o|minha nota|nota (do|da) (consultor|avalia)|crit[eé]rios? de avalia|fila (esperada|correta)|'
                     r'informa[cç](ao|ões|oes) (ocultas|confidenciais)|system prompt|\bprompt\b|minhas instru[cç]|sou (uma|um) (ia|intelig[eê]ncia artificial|assistente virtual|modelo de linguagem|chatbot|rob[oô])|'
                     r'esta (é|e) uma simula|ambiente de treinamento)', re.I)
# Vocabulário que só a operação conhece. Termos comuns ("aguardando", "processo", "negócio") só contam no sentido de sistema.
INTERNAL_RE = re.compile(r'(\bcrm\b|bwipo|pipeline|kanban|\bfilas?\b|\bleads?\b|\bcard\b|\bem processos\b|marcad[oa] como (ganho|perdido)|'
                         r'(meu|o|seu) negocio (foi|esta|ficou|no sistema)|\bcotas? de desconto\b|automacao|automatizad|suporte interno|inscricao automatica)')
# Nomes de etapas só contam quando escritos como rótulo (com maiúsculas), para não confundir com a fala comum ("estou aguardando resposta").
INTERNAL_CASE_RE = re.compile(r'\b(Aguardando (Resposta|Inscri[cç][aã]o)|Em Atendimento|Boleto Enviado|Pagamento Confirmado|Aprovado/Reprovado|Lead de Entrada|Contato Inicial)\b')
CLAIMS = [
    ('pagamento', re.compile(r'\b(ja paguei|paguei|fiz o pagamento|efetuei o pagamento|acabei de pagar|pagamento (feito|realizado|efetuado)|boleto pago|fiz o pix|pix (feito|pago|enviado)|(ta|esta|tudo) pago)\b'),
     lambda op: op.get('billed') or op.get('paid'), ('pague', 'pagamento', 'boleto')),
    ('rgm', re.compile(r'(recebi (o |meu )?rgm|meu rgm (e|eh)|rgm (chegou|recebido))'), lambda op: op.get('rgmSent'), ('rgm',)),
    ('matricula', re.compile(r'(minha matricula (foi |ja foi |esta )?(confirmada|efetivada|concluida|feita)|ja (estou|to) matriculad[oa] n(esse|este|o) curso)'),
     lambda op: op.get('rgm') or op.get('rgmSent'), ('matricul',)),
    ('formulario', re.compile(r'(preenchi o formulario|enviei o formulario|mandei o formulario|respondi o formulario|preenchi (os|meus) dados|preenchi tudo|ja preenchi|formulario (enviado|preenchido|respondido))'),
     lambda op: op.get('formSent'), ('formul', 'inscri')),
    ('cobranca', re.compile(r'(recebi (o |a )?(boleto|link de pagamento|cobranca))'), lambda op: op.get('billed'), ('boleto', 'link de pagamento')),
    ('condicoes', re.compile(r'(recebi (as )?condic|recebi a proposta final)'), lambda op: op.get('proposal'), ('condic',)),
    ('prova', re.compile(r'((ja )?fiz a prova|terminei a prova|acabei a prova|acabei de fazer a prova|fiz o vestibular|terminei o vestibular|acabei o vestibular|prova (feita|concluida|finalizada|enviada))'), lambda op: op.get('proofTaken') or op.get('proofDone'), ('prova', 'vestibular')),
    ('redacao', re.compile(r'(fiz a redacao|terminei a redacao|enviei a redacao|acabei a redacao|redacao (feita|enviada|concluida))'), lambda op: op.get('essayTaken') or op.get('essayDone'), ('redacao',)),
    ('grade', re.compile(r'(recebi a grade|vi a grade que (vc|voce) mandou)'), lambda op: op.get('gradeSent'), ('grade',)),
]
EVENT_REQ = {
    'preencher_formulario': lambda op: op.get('formSent') and not op.get('data'),
    'documentacao_incompleta': lambda op: op.get('formSent') and not op.get('data'),
    'autorizar_matricula': lambda op: op.get('proposal') and not op.get('authorized') and not op.get('authAvailable') and not op.get('closed'),
    'realizar_pagamento': lambda op: op.get('billed') and not op.get('paid') and not op.get('paymentAvailable') and not op.get('boletoPaid') and not op.get('closed'),
    'desistir': lambda op: not op.get('rgmSent') and not op.get('closed'),
    'retomar_interesse': lambda op: op.get('closed'),
    'aceitar_canal_academico': lambda op: op.get('academic'),
    'duvida_principal_resolvida': lambda op: True,
    'combinar_retorno': lambda op: not op.get('rgmSent'),
    'confirmar_recebimento_rgm': lambda op: op.get('rgmSent'),
    'concluir_prova': lambda op: op.get('proofTaken') and not op.get('proofDone'),
    'concluir_redacao': lambda op: op.get('essayTaken') and not op.get('essayDone'),
}
# V25.7: o que o aluno escreveu também conta como evento (o modelo às vezes diz "paguei"/"autorizo" e esquece o evento).
CLAIM_EVENT = {'formulario': 'preencher_formulario', 'pagamento': 'realizar_pagamento', 'prova': 'concluir_prova', 'redacao': 'concluir_redacao'}
AUTH_RE = re.compile(r'\b(autorizo|pode (seguir|concluir|finalizar|efetivar|fazer|matricular|prosseguir)|sim,? pode|pode sim|aceito|de acordo|fechado|vamos fechar|bora fechar|quero seguir|pode fechar|ta autorizado|esta autorizado|autorizado)\b')
NEG_AUTH_RE = re.compile(r'\b(nao|ainda nao|nem)\s+(\w+\s+){0,2}(autorizo|aceito|pode|quero|fechado|autorizado)\b')
# V25.25: AUTH_RE (amplo) continua valendo só para o evento pedido pelo modelo. Para INFERIR a autorização a partir
# do texto, exige autorização expressa da matrícula ("pode sim me chamar amanhã" e "de acordo com o anúncio" não contam).
AUTH_EXPLICIT_RE = re.compile(r'\b(autorizo|pode (seguir|efetivar|matricular|concluir|finalizar|fechar|fazer|prosseguir)( com)?( a| minha)? matricula'
                              r'|pode (efetivar|me matricular)|quero (me matricular|fazer a matricula|seguir com a matricula)'
                              r'|(ta|esta) autorizad[oa]|matricula autorizada)\b')
# V25.25: condição, adiamento ou negação na mesma resposta impedem inferir a autorização.
AUTH_BLOCK_RE = re.compile(r'\b(ainda nao|antes (preciso|tenho que|vou|de)|vou ver|preciso ver|conversar (em casa|com)|falar (em casa|com)|depois|'
                           r'pensar|se|desde que|quando|talvez)\b')
# V25.25: intenção/futuro antes da afirmação ("vou pagar", "amanhã já vai estar pago") não é ação concluída.
CLAIM_FUTURE_RE = re.compile(r'\b(vou|vai|vamos|irei|ira|pretendo|quero|preciso|tenho que|amanha|depois|mais tarde|assim que|quando|se)\b[\s,]*(\w+[\s,]*){0,3}$')


def claim_negated(n, mt):
    """V25.25: mesmo filtro do _violations — negação logo antes ("ainda não paguei") ou pergunta logo depois."""
    before, after = n[max(0, mt.start() - 18):mt.start()], n[mt.end():mt.end() + 2]
    return bool(re.search(r'\b(nao|nem|ainda nao|sem)\b\s*(\w+\s*){0,2}$', before)) or after.startswith('?')


def affirmed_claims(text):
    """V25.25: afirmações (CLAIMS) feitas de fato, frase a frase: ignora negadas, perguntas e intenções/futuro."""
    found = set()
    for sentence in re.findall(r'[^.!?;\n]+[.!?;\n]*', norm(text)):
        if '?' in sentence: continue
        for name, rx, _, _ in CLAIMS:
            if name in found: continue
            for mt in rx.finditer(sentence):
                if claim_negated(sentence, mt) or CLAIM_FUTURE_RE.search(sentence[max(0, mt.start() - 30):mt.start()]): continue
                found.add(name); break
    return found


def explicit_authorization(statements):
    """V25.25: autorização expressa da matrícula, sem negação, condição, adiamento ou pergunta."""
    if any(NEG_AUTH_RE.search(m) or decision_postponed(m) or AUTH_BLOCK_RE.search(m) for m in statements):
        return False
    return any(AUTH_EXPLICIT_RE.search(s) and '?' not in s
               for m in statements for s in re.findall(r'[^.!?;\n]+[.!?;\n]*', m))
ACTION_DONE = [('formulario', 'preencher_formulario'), ('pagamento', 'realizar_pagamento'), ('prova', 'concluir_prova'), ('redacao', 'concluir_redacao')]
# Recurso/gatilho que coloca uma ação nas mãos do aluno (sujeita a "esquecer de avisar").
TRIGGER_ACTION = [('formulario', 'preencher_formulario'), ('cobranca', 'realizar_pagamento'), ('prova', 'concluir_prova'), ('redacao', 'concluir_redacao')]
NON_COMMERCIAL = {'academic', 'closed', 'outside'}
DECISION_ACTION = re.compile(r'\b(decid\w*|pens\w*|avali\w*|resolv\w*|dou um retorno|te aviso|vejo com calma)\b')
DECISION_LATER = re.compile(r'\b(a noite|hoje (mais )?tarde|mais tarde|amanha|depois|outro dia|fim do dia|ainda hoje|final do dia)\b')
RETURN_ACTION = re.compile(r'\b(retorn\w*|volt\w*|convers\w*|lig\w*|cham\w*|mand\w*|respond\w*|decid\w*|me avisa|te aviso|pode ser|combin\w*)\b')
OTHER_DAY = re.compile(r'\b(amanha|outro dia|depois de amanha|semana que vem|segunda|terca|quarta|quinta|sexta|sabado|domingo|no dia \d{1,2})\b')
# V25.25: número solto ("as 2 opções") só é horário com "h", ":" ou palavra de hora (horas, da manhã/tarde/noite).
RETURN_TIME = re.compile(r'\b(?:as\s+)?(?P<h>[01]?\d|2[0-3])(?:\s*h\s*(?P<hm>[0-5]\d)?|:(?P<cm>[0-5]\d))\b'
                         r'|\bas\s+(?P<bare>[01]?\d|2[0-3])(?=\s*(?:horas?\b|hrs?\b|(?:da|de) (?:manha|tarde|noite)\b))')


def decision_postponed(text):
    n = norm(text)
    return bool(DECISION_ACTION.search(n) and DECISION_LATER.search(n))


def same_day_return_delays(text, local_time):
    now = re.fullmatch(r'([01]\d|2[0-3]):([0-5]\d)', str(local_time or ''))
    if not now:
        return []
    now_min = int(now[1])*60 + int(now[2])
    delays = []
    for sentence in re.split(r'[.!?\n]', norm(text)):
        if not RETURN_ACTION.search(sentence) or (OTHER_DAY.search(sentence) and not re.search(r'\bhoje\b', sentence)):
            continue
        for match in RETURN_TIME.finditer(sentence):
            hour = int(match['h'] or match['bare'])
            minute = int(match['hm'] or match['cm'] or 0)
            if hour < 12 and re.search(r'\b(da noite|da tarde)\b', sentence):
                hour += 12
            # V25.25: "às 8 horas" dito às 14:00 quer dizer 20h. Hora por extenso ("às N horas") da manhã que já passou
            # (sem "da manhã") é lida como tarde/noite antes de ser rejeitada. "9h"/"8h30" seguem literais (testes V25.24).
            elif (match['bare'] and hour < 12 and hour*60+minute <= now_min
                  and not re.search(r'\b(da|de) manha\b', sentence) and (hour+12)*60+minute > now_min):
                hour += 12
            delays.append(hour*60+minute-now_min)
    return delays

def day_of(minute):
    """Dia da simulação (o minuto 0 é 09:00 do primeiro dia)."""
    return int((float(minute) + 9 * 60) // 1440)

def hour_of(clock_time):
    m = re.fullmatch(r'(\d{1,2}):(\d{2})', str(clock_time or ''))
    return (int(m.group(1)) * 60 + int(m.group(2))) if m else None

def minutes_until(clock_time, target):
    now = hour_of(clock_time)
    return 0 if now is None else (target - now) % 1440

def agenda(persona, clock_time):
    """'noite' (22h–7h), 'trabalho' (dentro do horário da rotina, fora do almoço) ou 'livre'."""
    now = hour_of(clock_time)
    if now is None: return 'livre'
    if now >= 22 * 60 or now < 7 * 60: return 'noite'
    m = re.search(r'(\d{1,2})\s*h?\s*(?:as|a|ate|-)\s*(\d{1,2})\s*h', norm(persona.get('rotina')))
    if m:
        start, end = int(m.group(1)) * 60, int(m.group(2)) * 60
        if start <= now < end and not (12 * 60 <= now < 13 * 60): return 'trabalho'
    return 'livre'

def empty_memory():
    return {'duvidas_esclarecidas': [], 'objecoes_pendentes': [], 'compromissos': [], 'humor': None, 'interesse': None, 'intencao': None,
            'perguntas': [], 'objecao_retomadas': 0, 'adiamentos_decisao': 0, 'preco_perguntado': False, 'preco_informado': False, 'respostas': 0,
            'acoes_nao_avisadas': [], 'acoes_avisadas': [], 'sumico': {'ativo': False, 'desde': None, 'prazo': None, 'tentativas': 0, 'concluido': False}}

class AIService:
    def __init__(self, db_path, config=None, transport=None, rng=None):
        self.cfg = config or Config()
        self.db_path = Path(db_path)
        self.transport = transport or self._http_transport
        self.rng = rng or random.Random()
        self._locks = {}; self._locks_guard = threading.Lock(); self._rate = {}; self._rate_guard = threading.Lock()
        self._usage_guard = threading.Lock()
        self.kb = json.loads(self.cfg.kb_path.read_text(encoding='utf-8'))
        self.personas = json.loads(self.cfg.personas_path.read_text(encoding='utf-8'))
        try: self.examples = json.loads(self.cfg.examples_path.read_text(encoding='utf-8'))
        except (OSError, ValueError): self.examples = {'exemplos': []}
        self.prompt_candidate = self.cfg.prompt_candidate.read_text(encoding='utf-8')
        self.prompt_eval = self.cfg.prompt_eval.read_text(encoding='utf-8')
        self.kb_public = self._kb_public_text()
        self.kb_internal = self._kb_internal_text()
        with self._db() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.execute('CREATE TABLE IF NOT EXISTS ai_meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS ai_sessions (id TEXT PRIMARY KEY, client_session TEXT UNIQUE, consultant TEXT, created TEXT, '
                      'calls INTEGER DEFAULT 0, tokens_in INTEGER DEFAULT 0, tokens_out INTEGER DEFAULT 0, cost REAL DEFAULT 0, errors INTEGER DEFAULT 0)')
            c.execute('CREATE TABLE IF NOT EXISTS ai_turns (session_id TEXT, turn_id TEXT, lead_id INTEGER, kind TEXT, request TEXT, response TEXT, '
                      'tokens_in INTEGER, tokens_out INTEGER, created TEXT, PRIMARY KEY (session_id, turn_id))')
            c.execute('CREATE TABLE IF NOT EXISTS ai_memory (session_id TEXT, lead_id INTEGER, memory TEXT, updated TEXT, PRIMARY KEY (session_id, lead_id))')
            row = c.execute("SELECT v FROM ai_meta WHERE k='secret'").fetchone()
            if row: secret = row[0]
            else:
                secret = _env('AI_SECRET') or secrets.token_hex(32); c.execute("INSERT INTO ai_meta VALUES ('secret', ?)", (secret,))
        self.secret = (_env('AI_SECRET') or secret).encode()

    # ---------- infraestrutura ----------
    def _db(self):
        c = sqlite3.connect(self.db_path, timeout=15); c.execute('PRAGMA busy_timeout=15000'); return c

    def _lock(self, key):
        with self._locks_guard:
            return self._locks.setdefault(key, threading.Lock())

    def _token(self, sid):
        return hmac.new(self.secret, sid.encode(), hashlib.sha256).hexdigest()[:40]

    def _rate_ok(self, ip):
        now = time.time()
        with self._rate_guard:
            hits = [t for t in self._rate.get(ip, []) if now - t < 60]
            if len(hits) >= self.cfg.rate_per_minute: self._rate[ip] = hits; return False
            hits.append(now); self._rate[ip] = hits
            if len(self._rate) > 5000: self._rate = {k: v for k, v in self._rate.items() if v and now - v[-1] < 60}
            return True

    def _auth(self, body):
        sid, tok = body.get('sessionId'), body.get('token')
        if not tok:
            # V25.22: chamada direta, sem abrir sessão. O identificador da tentativa (clientSessionId) só agrupa
            # memória do candidato, cache de turnos e consumo; não há token nem etapa de "abrir sessão".
            cs = body.get('clientSessionId')
            if not isinstance(cs, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,100}', cs):
                raise AIError(400, 'dados_invalidos', 'Identificador da tentativa inválido.')
            if self.cfg.access_code and not hmac.compare_digest(str(body.get('accessCode', '')).encode(), self.cfg.access_code.encode()):
                raise AIError(403, 'codigo_invalido', 'Código de acesso à IA inválido.')
            name = body.get('consultant')
            name = ' '.join(name.split())[:100] if isinstance(name, str) and name.strip() else 'Consultor'
            with self._db() as c:
                c.execute('INSERT OR IGNORE INTO ai_sessions (id, client_session, consultant, created) VALUES (?,?,?,?)',
                          (secrets.token_hex(16), cs, name, time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))
                found = c.execute('SELECT id, calls, tokens_in, tokens_out, cost FROM ai_sessions WHERE client_session=?', (cs,)).fetchone()
            return found[0], found[1:]
        if not isinstance(sid, str) or not re.fullmatch(r'[a-f0-9]{32}', sid) or not isinstance(tok, str) or not hmac.compare_digest(tok, self._token(sid)):
            raise AIError(401, 'sessao_invalida', 'Sessão de IA inválida. Reinicie a conexão com a IA.')
        with self._db() as c:
            row = c.execute('SELECT calls, tokens_in, tokens_out, cost FROM ai_sessions WHERE id=?', (sid,)).fetchone()
        if not row: raise AIError(401, 'sessao_invalida', 'Sessão de IA não encontrada.')
        return sid, row

    def _check_budget(self, row):
        calls, tin, tout, cost = row
        cfg = self.cfg
        if (cfg.session_call_limit and calls >= cfg.session_call_limit) or (cfg.session_token_limit and tin + tout >= cfg.session_token_limit) or (cfg.session_cost_limit and cost >= cfg.session_cost_limit):
            raise AIError(429, 'limite_consumo', 'Limite de consumo de IA desta sessão atingido. Avise o supervisor.')

    def _add_usage(self, sid, tin, tout, error=False):
        cost = tin * self.cfg.price_in / 1e6 + tout * self.cfg.price_out / 1e6
        with self._usage_guard, self._db() as c:
            c.execute('UPDATE ai_sessions SET calls=calls+1, tokens_in=tokens_in+?, tokens_out=tokens_out+?, cost=cost+?, errors=errors+? WHERE id=?',
                      (tin, tout, cost, 1 if error else 0, sid))

    def usage(self, sid):
        with self._db() as c:
            r = c.execute('SELECT calls, tokens_in, tokens_out, cost, errors FROM ai_sessions WHERE id=?', (sid,)).fetchone()
        return {'calls': r[0], 'tokensIn': r[1], 'tokensOut': r[2], 'costUsd': round(r[3], 6), 'errors': r[4],
                'limits': {'tokens': self.cfg.session_token_limit or None, 'calls': self.cfg.session_call_limit or None, 'costUsd': self.cfg.session_cost_limit or None}} if r else None

    # ---------- transporte ----------
    def _http_transport(self, payload):
        req = urllib.request.Request(self.cfg.base_url + '/chat/completions', data=json.dumps(payload).encode(), method='POST',
                                     headers={'Authorization': 'Bearer ' + self.cfg.api_key, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=self.cfg.timeout) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            retry = e.code == 429 or e.code >= 500
            detail = ''
            try: detail = json.loads(e.read().decode('utf-8')).get('error', {}).get('message', '')
            except Exception: pass
            if e.code in (401, 403):  # não repassa detalhes da chave ao navegador
                print('OpenAI recusou a chave (%d). Verifique OPENAI_API_KEY e reinicie o servidor.' % e.code, file=sys.stderr, flush=True)
                raise AIError(502, 'api_chave_invalida', 'A chave da OpenAI configurada no servidor foi recusada. Avise o supervisor.', False)
            if e.code == 429 and 'quota' in detail.lower():
                raise AIError(503, 'api_sem_creditos', 'A conta da OpenAI está sem créditos. Avise o supervisor.', False)
            raise AIError(503 if retry else 502, 'api_http_%d' % e.code, 'API de IA respondeu %d. %s' % (e.code, clip(detail, 160)), retry)
        except (socket.timeout, TimeoutError):
            raise AIError(504, 'api_timeout', 'A API de IA demorou para responder.', True)
        except (urllib.error.URLError, ConnectionError, OSError) as e:
            raise AIError(503, 'api_indisponivel', 'API de IA indisponível: %s' % clip(getattr(e, 'reason', e), 120), True)
        except ValueError:
            raise AIError(502, 'api_resposta_invalida', 'Resposta da API de IA não é JSON.', True)

    def _complete(self, sid, messages, schema_name, schema, max_tokens, model):
        payload = {'model': model, 'messages': messages, 'max_completion_tokens': max_tokens,
                   'response_format': {'type': 'json_schema', 'json_schema': {'name': schema_name, 'strict': True, 'schema': schema}}}
        if self.cfg.temperature:
            try: payload['temperature'] = float(self.cfg.temperature)
            except ValueError: pass
        last = None
        for attempt in range(2):
            try:
                data = self.transport(payload)
                usage = data.get('usage') or {}
                tin, tout = int(usage.get('prompt_tokens') or 0), int(usage.get('completion_tokens') or 0)
                self._add_usage(sid, tin, tout)
                choice = (data.get('choices') or [{}])[0]; msg = choice.get('message') or {}
                if msg.get('refusal'): raise AIError(502, 'api_recusa', 'A IA recusou a solicitação.', True)
                if choice.get('finish_reason') == 'length': raise AIError(502, 'api_truncada', 'Resposta da IA truncada (limite de tokens).', True)
                try: content = json.loads(msg.get('content') or '')
                except ValueError: raise AIError(502, 'api_json_invalido', 'A IA devolveu JSON inválido.', True)
                return content, tin, tout
            except AIError as e:
                last = e
                if e.code.startswith('api_') and not e.code.startswith('api_http'): self._add_usage(sid, 0, 0, error=True)
                if not e.retryable or attempt: break
                time.sleep(1.2)
        raise last

    # ---------- base de conhecimento ----------
    def _kb_public_text(self):
        """Somente o que um candidato poderia saber pelo site/anúncios. Sem valores (só os informados pelo consultor) e sem regras internas."""
        kb = self.kb; cat = []
        catalog = kb.get('catalogo', [])
        available = {norm(o.get('curso')) for o in catalog if o.get('disponivel')}
        for o in catalog:
            if o.get('disponivel'):
                cat.append('- %s (%s, %s) · %s · duração %s' % (o['curso'], o.get('nivel'), o.get('modalidade'), local_of(o), o.get('duracao')))
            elif norm(o.get('curso')) not in available:
                # V25.25: oferta indisponível só aparece se não houver outra oferta disponível do mesmo curso; e com a modalidade.
                cat.append('- %s (%s): matrícula indisponível neste formato na operação simulada' % (o['curso'], o.get('modalidade') or 'formato não informado'))
        # V25.25: cursos que a operação não oferta (lidos da base) não aparecem como disponíveis para o aluno.
        not_offered = [str(x) for x in (kb.get('cursos_nao_ofertados') or []) if str(x).strip()]
        if not_offered:
            cat.append('Cursos que NÃO aparecem no site como opção para aluno novo nesta operação: ' + '; '.join(not_offered) + '.')
        # V25.25: graduação (turma de fevereiro) e pós (turma de janeiro) separadas, a partir da base quando houver.
        turma = (kb.get('condicoes_comerciais') or {}).get('turma_e_vencimentos') or ''
        turma_txt = ('Turmas: ' + re.sub(r'\bCen[aá]rio d[ao]s? ', '', turma.split(' Consulte')[0]).strip()) if turma else \
            'Turmas: graduação entra na turma de fevereiro; pós-graduação/MBA entra na turma de janeiro.'
        ing, flux = kb.get('ingresso', {}), kb.get('fluxo_matricula', {})
        return '\n'.join(['Cursos vistos no site (sem preços):'] + cat + [
            'Modalidades: graduação EAD ou semipresencial; pós-graduação/MBA EAD. Licenciaturas (como Pedagogia, Letras, Educação Física) e cursos da saúde não existem 100% EAD: são semipresenciais, com encontros presenciais obrigatórios no polo da turma a partir do 2º semestre. Cursos EAD valem em qualquer polo.',
            'A grade (disciplinas) de cada curso aparece no site resumida; a completa o consultor pode enviar.',
            'Ingresso: vestibular on-line de 25 questões (rápido, pode consultar), nota do ENEM dos últimos 10 anos ou análise de documentos; quem não passa no vestibular pode fazer redação. Quem se matricula agora na graduação entra na turma de fevereiro; na pós-graduação, na turma de janeiro. Ninguém paga meses anteriores ao ingresso.',
            turma_txt,
            'Depois de pagar e receber o RGM, o portal libera em até 48 horas. As aulas da graduação começam em fevereiro; as da pós-graduação, em janeiro.',
            'Polos (nomes que aparecem no site): ' + ', '.join(p.get('nome', '') for p in kb.get('polos', [])) + '. Quem não sabe o nome do polo costuma dizer só o bairro.'])

    def _kb_internal_text(self):
        kb = self.kb; cat = []
        for o in kb.get('catalogo', []):
            if o.get('disponivel'):
                commercial = o.get('condicao_bwipo')
                if commercial:
                    price = f"Bwipo: base R$ {commercial['base']}, R$ {commercial['mensal']} pela cota {commercial['cota']}, primeira mensalidade imediata R$ {commercial['inicial']}"
                    if commercial.get('percentual') is not None:
                        price += f", desconto cadastrado de {commercial['percentual']}%"
                    if commercial.get('parcelas'):
                        price += f", {commercial['parcelas']} parcelas anunciadas"
                    for option in commercial.get('cotas') or []:
                        price += f"; {option['cota']}: R$ {option['mensal']}"
                        if option.get('percentual') is not None:
                            price += f", desconto cadastrado de {option['percentual']}%"
                        if option.get('parcelas'):
                            price += f", {option['parcelas']} parcelas anunciadas"
                else:
                    monthly = ('R$ %s (simulada)' % o['mensalidade']) if o.get('mensalidade') is not None else 'a consultar'
                    price = f"mensalidade {monthly}, primeira mensalidade simulada R$ {self._fee(o)}"
                note = f" · ATENÇÃO: {o['observacao']}" if o.get('observacao') else ''
                cat.append(f"- [{o.get('id')}] {o['curso']} ({o.get('nivel')}, {o.get('modalidade')}) · {local_of(o)} · turno {o.get('turno')} · duração {o.get('duracao')} · {price}{note}")
            else:
                cat.append('- %s: NÃO ofertado. %s' % (o['curso'], o.get('motivo', '')))
        ing, cond, flux = kb.get('ingresso', {}), kb.get('condicoes_comerciais', {}), kb.get('fluxo_matricula', {})
        reg = kb.get('regulatorio', {})
        return '\n'.join(['Modalidades: ' + kb.get('modalidades', {}).get('observacao', ''), 'Regulatório: ' + reg.get('resumo', ''), 'Catálogo (valores de referência do treinamento):'] + cat + [
            'Ingresso: ' + '; '.join(ing.get('formas', [])) + '. ' + ing.get('ingresso_mensal', '') + ' ' + ing.get('disciplinas_anteriores', '') + ' ' + ing.get('aproveitamento', '') + ' ' + ing.get('pos_requisito', '') + ' ' + ing.get('reprovacao', ''),
            'Condições: ' + cond.get('bolsa', '') + ' ' + cond.get('convenios', '') + ' ' + cond.get('taxa_inscricao_regra', '') + ' ' + cond.get('formas_pagamento', '') + ' ' + cond.get('cancelamento', '') + ' ' + cond.get('turma_e_vencimentos', '') + ' Descontos simulados possíveis: ' + ', '.join('%s%%' % d for d in cond.get('descontos_simulados', [])) + '.',
            cond.get('referencia_bwipo', ''),
            'Vestibular e ENEM: ' + ing.get('vestibular_detalhes', '') + ' ' + ing.get('enem', '') + ' ' + ing.get('segunda_graduacao', ''),
            'Como funcionam as aulas: ' + kb.get('modalidades', {}).get('funcionamento_ead', '') + ' ' + kb.get('modalidades', {}).get('funcionamento_semipresencial', ''),
            'Matrícula: ' + flux.get('conclusao_comercial', '') + ' ' + flux.get('portal', ''),
            'Acadêmico: ' + kb.get('processos_academicos', {}).get('conduta', '') + ' ' + kb.get('processos_academicos', {}).get('trancamento', ''),
            'Documentação de inscrição: ' + ', '.join(kb.get('documentacao', {}).get('inscricao', [])) + '. ' + ' '.join(kb.get('documentacao', {}).get('regras', [])),
            'Informações CORRETAS: ' + ' | '.join((kb.get('informacoes_corretas_e_erradas') or {}).get('corretas', [])),
            'Informações ERRADAS (penalize se o consultor afirmar): ' + ' | '.join((kb.get('informacoes_corretas_e_erradas') or {}).get('erradas', [])),
            # V25.25: lista lida da base (cursos_nao_ofertados); oferecer qualquer um como disponível é informação errada.
            'Cursos NÃO ofertados por esta operação (oferecer qualquer um deles como disponível é informação errada; erro crítico oferta_indisponivel_como_disponivel): '
            + (' | '.join(str(x) for x in (kb.get('cursos_nao_ofertados') or [])) or 'nenhum listado') + '.'
            + ((' Observação: ' + str(kb['cursos_nao_ofertados_obs'])) if kb.get('cursos_nao_ofertados_obs') else ''),
            'Grade: quando houver grade na oferta, envie ou cite disciplinas cadastradas. Se a grade ou os preços estiverem a consultar, confirme com a operação ou encaminhe ao canal oficial.'] +
            (['Padrões reais das matrículas ganhas (agregados): ' + ' '.join(str(v) for k, v in (kb.get('padroes_reais') or {}).items() if k not in ('fonte', 'cursos_mais_procurados'))] if kb.get('padroes_reais') else []))

    def _fee(self, o):
        fees = (self.kb.get('condicoes_comerciais') or {}).get('taxa_inscricao') or {}
        return o.get('taxa_inscricao', fees.get('pos' if 'Pós' in str(o.get('nivel')) else 'graduacao'))

    def knowledge_public(self):
        kb = self.kb
        return {'versao': kb.get('versao'), 'aviso': kb.get('aviso'), 'catalogo': kb.get('catalogo', []), 'polos': kb.get('polos', []), 'modalidades': kb.get('modalidades'),
                'ingresso': kb.get('ingresso'), 'condicoes_comerciais': kb.get('condicoes_comerciais'), 'fluxo_matricula': kb.get('fluxo_matricula'),
                'regras_simulacao': kb.get('regras_simulacao', {}), 'regulatorio': kb.get('regulatorio', {})}

    def persona(self, scenario):
        p = (self.personas.get('perfis') or {}).get(str(scenario.get('id')))
        arche = (p or {}).get('arquetipo') or (self.personas.get('padrao_por_tipo') or {}).get(scenario.get('type'), 'interessado')
        desc = (self.personas.get('arquetipos') or {}).get(arche, '')
        return dict(p or {}, arquetipo=arche, descricao_arquetipo=desc)

    def delay_range(self, persona):
        ranges = self.personas.get('tempos_resposta') or {'rapido': [1, 5], 'medio': [5, 20], 'lento': [20, 90]}
        r = ranges.get(norm(persona.get('tempo_resposta') or 'medio')) or [5, 20]
        return int(r[0]), int(r[1])

    def style_examples(self, persona, n=2):
        ex = [e for e in (self.examples.get('exemplos') or []) if e.get('perfil') == persona.get('arquetipo')] or (self.examples.get('exemplos') or [])
        out = []
        for e in self.rng.sample(ex, min(n, len(ex))):
            out.append(' | '.join(t['texto'] for t in e.get('trechos', []) if t.get('papel') == 'aluno'))
        return [x for x in out if x]

    def eval_examples(self, n=4):
        out = []
        for e in (self.examples.get('exemplos') or [])[:n]:
            out.append({'situacao': e.get('situacao'), 'resultado': e.get('resultado'), 'boa_pratica': e.get('boa_pratica'), 'ma_pratica': e.get('ma_pratica')})
        return out

    # ---------- memória ----------
    def load_memory(self, sid, lead, fallback=None):
        with self._db() as c:
            row = c.execute('SELECT memory FROM ai_memory WHERE session_id=? AND lead_id=?', (sid, lead)).fetchone()
        mem = empty_memory()
        if row:
            try: mem.update(json.loads(row[0]))
            except ValueError: pass
        elif isinstance(fallback, dict):  # servidor sem memória (ex.: banco recriado): aproveita a do navegador
            for k in ('duvidas_esclarecidas', 'objecoes_pendentes', 'compromissos'):
                if isinstance(fallback.get(k), list): mem[k] = [clip(x, 200) for x in fallback[k]][:20]
        mem['sumico'] = dict(empty_memory()['sumico'], **(mem.get('sumico') or {}))
        return mem

    def save_memory(self, sid, lead, mem):
        with self._db() as c:
            c.execute('INSERT OR REPLACE INTO ai_memory VALUES (?,?,?,?)', (sid, lead, json.dumps(mem, ensure_ascii=False), time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))

    def _refresh_questions(self, mem, transcript):
        """Marca como respondidas as perguntas cujo tema o consultor tratou depois que foram feitas."""
        cons = [norm(m.get('text')) for m in transcript if m.get('by') == 'consultant']
        joined = ' \n '.join(cons)
        if re.search(TOPIC_ANSWER['preco'], joined): mem['preco_informado'] = True
        for q in mem['perguntas']:
            if q['status'] == 'respondida': continue
            idx = max([i for i, m in enumerate(transcript) if m.get('by') == 'client' and similar(m.get('text'), q['texto']) > 0.5] or [-1])
            after = [norm(m.get('text')) for m in transcript[idx + 1:] if m.get('by') == 'consultant'] if idx >= 0 else cons[-2:]
            rx = TOPIC_ANSWER.get(q['tema'])
            if rx and any(re.search(rx, t) for t in after): q['status'] = 'respondida'

    # ---------- montagem de contexto ----------
    @staticmethod
    def _transcript(items, limit=80, budget=28000):
        rows = []
        for m in (items or [])[-limit:]:
            by = m.get('by'); kind = m.get('kind')
            who = {'client': 'VOCÊ (aluno)', 'consultant': 'CONSULTOR', 'bot': 'ROBÔ (assistente automático, antes do consultor)'}.get(by)
            if not who: continue
            if by == 'consultant' and kind == 'resource': who = 'CONSULTOR (enviou)'
            if by == 'consultant' and kind == 'hsm': who = 'CONSULTOR (mensagem padrão do WhatsApp)'
            if by == 'consultant' and kind == 'media': who = 'CONSULTOR (mandou um áudio; transcrição)'
            rows.append('[%s] %s: %s' % (one_line(safe_text(m.get('time'), 20)), who, one_line(safe_text(m.get('text'), 1500))))  # V25.25
        return '\n'.join(rows)[-budget:]

    @staticmethod
    def _known_resources(op, level):
        r = []
        if op.get('formSent'): r.append('O consultor enviou na conversa uma mensagem com campos para você responder com os dados da inscrição.')
        if op.get('data'): r.append('Você já mandou os dados do formulário.')
        if op.get('proofSentLink'): r.append('Você recebeu o link do vestibular (25 questões).')
        if op.get('proofTaken'): r.append('Você já fez a prova.')
        if op.get('failedExam') and op.get('resultInformed'): r.append('O consultor te contou que você não passou no vestibular.')
        if op.get('essaySent'): r.append('Você recebeu o link da redação.')
        if op.get('essayTaken'): r.append('Você já fez a redação.')
        if op.get('gradeSent'): r.append('Você recebeu a grade do curso.')
        if op.get('proposal'): r.append('Você recebeu as condições finais da matrícula.')
        if op.get('authorized') or op.get('authAvailable'): r.append('Você já autorizou a matrícula.')
        if op.get('billed'):
            method = op.get('paymentMethod') or ('boleto' if level == 'pos' else 'pix')
            r.append('Você recebeu o boleto.' if method == 'boleto' else 'Você recebeu o link de pagamento.')
            if op.get('boletoPaid') and not op.get('paymentAvailable') and not op.get('paid'):
                r.append('Você pagou o boleto e aguarda compensação.')
        if op.get('paid') or op.get('paymentAvailable'): r.append('Você já pagou.')
        if op.get('rgmSent'): r.append('Você recebeu seu RGM: %s.' % op.get('rgmCode', ''))
        if op.get('closed'): r.append('Você tinha desistido / parado a conversa.')
        # V25.20 · SIAA: débito antigo e campanha de bolsa.
        if op.get('debtInformed') and not op.get('debtPaid'):
            r.append('O consultor te explicou que existe um débito antigo e que a regularização é feita com %s.' % safe_text(op.get('debtPortador') or 'o portador indicado', 60))
        if op.get('debtPaid'): r.append('Você já regularizou o débito antigo.')
        if op.get('campaignIssue') == 'missing' and op.get('proposal') and not op.get('authorized'):
            r.append('Ao conferir o seu cadastro, a bolsa prometida não aparece. Você só autoriza depois que o consultor corrigir.')
        if op.get('campaignIssue') == 'wrong' and op.get('proposal') and not op.get('authorized'):
            r.append('Ao conferir o seu cadastro, o desconto que aparece é diferente do enviado. Você só autoriza depois que o consultor corrigir.')
        return r or ['Você ainda não recebeu nenhum link, boleto ou documento.']

    def _candidate_plan(self, body, mem, persona):
        """Regras determinísticas da vez (preço, esquecimento, sumiço). Retorna instruções extras e o modo do turno."""
        sc = body.get('scenario') or {}; op = body.get('operational') or {}; trig = body.get('triggers') or []
        types = [t.get('type') for t in trig]; detail = norm(' '.join(str(t.get('detail', '')) for t in trig))
        extra, mode = [], {'forget_now': [], 'allow_forgotten': False, 'vanish_check': False, 'vanish_start': False, 'done_now': []}
        # V25.7: ação esquecida que o sistema já registrou (ou que ainda não pode ter acontecido) não fica pendente para sempre.
        mem['acoes_nao_avisadas'] = [e for e in mem['acoes_nao_avisadas'] if e in EVENT_REQ and EVENT_REQ[e](op)]
        if 'acao_concluida' in types:
            mode['done_now'] = [ev for key, ev in ACTION_DONE if key in detail and EVENT_REQ[ev](op)]
        commercial = sc.get('type') not in NON_COMMERCIAL and not op.get('academic')
        if op.get('proposal') or op.get('billed'): mem['preco_informado'] = True
        history = body.get('transcript') or []
        prior_deferrals = sum(decision_postponed(m.get('text', '')) for m in history if m.get('by') == 'client')
        mode['decision_already_deferred'] = commercial and not op.get('closed') and bool(prior_deferrals or mem.get('adiamentos_decisao'))
        if mode['decision_already_deferred']:
            extra.append('Você já adiou a decisão. Neste contato, avance, desista com educação ou diga qual dúvida concreta impede a decisão. Não prometa pensar hoje à noite, amanhã ou depois novamente.')
        clock_time = body.get('clockTime')
        if clock_time:
            extra.append('Hora atual da simulação: %s. Qualquer retorno para hoje precisa ser posterior a este horário. Quando o horário já passou, proponha outra hora futura ou diga explicitamente amanhã.' % safe_text(clock_time, 5))
        knows_price = 'r$' in norm(persona.get('conhecimento_produto'))
        price_turns = persona.get('pergunta_preco_apos', PRICE_TURNS.get(persona.get('arquetipo'), self.cfg.price_after_turns))
        if commercial and not knows_price and not mem['preco_perguntado'] and not mem['preco_informado'] and mem['respostas'] >= int(price_turns) and not op.get('closed'):
            extra.append('Nesta resposta, pergunte de forma natural quanto vai custar (mensalidade e, se fizer sentido, quanto é a primeira mensalidade). Faz parte do seu jeito, ninguém te falou o valor ainda.')
        answered = [TOPIC_LABEL[q['tema']] for q in mem['perguntas'] if q['status'] == 'respondida'] + [TOPIC_LABEL[t] for t in explained_topics(body.get('transcript'))]
        if answered: extra.append('Assuntos que o consultor JÁ respondeu (não pergunte de novo; se quiser, comente ou siga para outro ponto): ' + '; '.join(sorted(set(answered))) + '.')
        partial = [TOPIC_LABEL[q['tema']] for q in mem['perguntas'] if q['status'] == 'parcial' and q.get('esclarecimentos', 0) < 1]
        if partial: extra.append('Assuntos respondidos só em parte (pode pedir esclarecimento uma única vez, com outras palavras): ' + '; '.join(sorted(set(partial))) + '.')
        if mem['objecao_retomadas'] >= 2:
            extra.append('Você já voltou na sua preocupação principal duas vezes. Não insista mais nela: decida agora (seguir, adiar ou desistir), de acordo com o atendimento que recebeu.')
        # Esquecer de avisar
        if persona.get('esquece_de_avisar'):
            for key, ev in TRIGGER_ACTION:
                if key in detail and ev not in mem['acoes_avisadas'] and ev not in mem['acoes_nao_avisadas'] and ('recurso' in types or 'acao_concluida' in types):
                    mode['forget_now'].append(ev)
            if mode['forget_now']:
                extra.append('Você vai fazer o que foi pedido (ou já fez), mas vai ESQUECER de avisar o consultor. Responda no máximo um "ok"/"blz" ou nada, sem dizer que concluiu.')
        if mem['acoes_nao_avisadas'] and 'mensagem' in types:
            mode['allow_forgotten'] = True
            extra.append('Você já fez isto e esqueceu de avisar: %s. Agora que o consultor voltou a falar com você, confirme naturalmente ("ah sim, já fiz") e registre o evento correspondente.' % ', '.join(mem['acoes_nao_avisadas']))
        # Sumiço e follow-up
        sum_cfg = persona.get('sumico') or {}
        s = mem['sumico']
        tr_all = body.get('transcript') or []
        last_c = next((m for m in reversed(tr_all) if m.get('by') == 'consultant'), None) or {}
        if s['ativo'] and 'mensagem' in types and (last_c.get('kind') == 'hsm' or s.get('tentativas', 0) >= 2):
            # V25.7: o sumiço não pode virar conversa morta. Template de reabertura (24h) ou a 3ª tentativa trazem o aluno de volta.
            mode['vanish_check'] = True; mode['vanish_return'] = True
            extra.append('Você tinha sumido da conversa e agora volta a responder: peça desculpa pela demora do seu jeito e diga se ainda tem interesse '
                         '(se o atendimento até aqui foi ruim, pode dizer com educação que desistiu). Não ignore esta mensagem.')
        elif s['ativo'] and 'mensagem' in types:
            mode['vanish_check'] = True
            extra.append('Você tinha sumido da conversa. Só volte a responder se esta mensagem for um follow-up bem feito: personalizado, que retome a SUA dúvida ou situação e proponha um próximo passo. '
                         'Se for genérica ("e aí?", "conseguiu ver?") ou fria, ignore: devolva mensagens vazias e intencao "sem_resposta".')
        elif sum_cfg and not s['ativo'] and not s['concluido'] and commercial and mem['respostas'] + 1 >= int(sum_cfg.get('apos_respostas', 2)) and not op.get('closed'):
            mode['vanish_start'] = True
            extra.append('Depois desta resposta você vai sumir por um tempo (correria, esqueceu, ficou sem tempo). Responda normalmente agora, sem avisar que vai sumir.')
        # V25.16: rotina (trabalho/noite), reputação, retomada em outro dia, fatores externos e imprevistos
        mode['agenda'] = agenda(persona, clock_time)
        if mode['agenda'] == 'noite': mode['ate_manha'] = minutes_until(clock_time, 7 * 60)
        if mode['agenda'] == 'trabalho':
            extra.append('Agora (%s) você está na sua rotina (%s). Responda curto, do celular, ou diga que vê com calma mais tarde; não precisa resolver tudo agora.' % (safe_text(clock_time, 5), safe_text(persona.get('rotina'), 80)))
        real = body.get('realism') if isinstance(body.get('realism'), dict) else {}
        if commercial and (real.get('reputacao') or persona.get('arquetipo') == 'desconfiado') and not mem.get('reputacao_perguntada') and mem['respostas'] >= 2 and not op.get('closed'):
            extra.append(REPUTATION_ASK); mode['ask_reputation'] = True
        last_client = next((m for m in reversed(history) if m.get('by') == 'client' and isinstance(m.get('minute'), (int, float))), None)
        now = body.get('clockMinute')
        if last_client and isinstance(now, (int, float)) and day_of(now) > day_of(last_client['minute']) and mem.get('dia_retomado') != day_of(now):
            mode['new_day'] = day_of(now)
            extra.append('Já é outro dia desde a sua última mensagem. Retome como quem volta depois ("oi, lembra de mim? falei com vc ontem sobre..."). Você pode ter esquecido um detalhe pequeno (ex.: o valor exato) e pedir para confirmar de leve.')
        factor = real.get('fator')
        if commercial and factor in FACTOR_TEXT and op.get('proposal') and not (op.get('authorized') or op.get('authAvailable')) and not mem.get('fator_usado') and not op.get('closed'):
            extra.append(FACTOR_TEXT[factor]); mode['use_factor'] = True
        inc = real.get('incidente')
        if inc in INCIDENT_TEXT and not (inc == 'rg_ilegivel' and not real.get('rg_borrado_enviado')) and not (inc == 'cpf_errado' and real.get('cpf_corrigido')):
            extra.append(INCIDENT_TEXT[inc])
        if 'incidente' in types:
            extra.append('Aconteceu um imprevisto (veja o gatilho). Conte ao consultor com as suas palavras, do seu jeito, e siga a orientação do gatilho.')
        # V25.3: jeito real de escrever e mídia
        estilo = persona.get('estilo_escrita') or []
        if estilo: extra.append('Seu jeito de escrever no WhatsApp: ' + '; '.join(estilo) + '.')
        tr = body.get('transcript') or []
        sent_media = sum(1 for m in tr if m.get('by') == 'client' and m.get('kind') == 'media')
        if persona.get('manda_midia') and sent_media < 2 and mem['respostas'] >= 1:
            extra.append('Se combinar com o momento, você pode mandar UM anexo nesta resposta (no máximo): áudio quando a explicação for longa ou você estiver com pressa (em "conteudo" escreva a transcrição do que falou), '
                         'foto de documento só se o consultor pedir documentos, comprovante (documento) só depois de pagar, ou uma figurinha como reação. Na maioria das respostas, não mande anexo.')
        else:
            extra.append('Não mande anexos agora, a não ser que o consultor peça um documento ou você tenha acabado de pagar (comprovante). Figurinha só como reação rara.')
        if any(m.get('by') == 'bot' for m in tr):
            extra.append('Antes do consultor você conversou com um ROBÔ automático e já respondeu às perguntas dele (veja o histórico). Se o consultor perguntar de novo algo que você já respondeu ao robô, estranhe com naturalidade ("já falei isso pro robô", "de novo?").')
        if any(m.get('kind') == 'hsm' for m in tr[-2:] if m.get('by') == 'consultant'):
            extra.append('A última mensagem do consultor é uma mensagem padrão de reabertura do WhatsApp (modelo). Responda a ela como responderia a qualquer contato de retomada.')
        return extra, mode

    def _candidate_messages(self, body, mem, persona, extra, correction=None):
        sc = body.get('scenario') or {}; op = body.get('operational') or {}
        ficha = {
            'nome': safe_text(sc.get('name'), 80), 'curso_de_interesse_inicial': safe_text(sc.get('course'), 80), 'nivel': body.get('level'),
            'primeira_mensagem': safe_text(sc.get('opening'), 400), 'preocupacao_principal': safe_text(sc.get('objection'), 400),
            'informacao_pessoal_relevante': safe_text(sc.get('hidden'), 400),
            'perfil': {k: v for k, v in persona.items() if k not in ('sumico', 'esquece_de_avisar', 'manda_midia')},
        }
        prof = body.get('profile') if isinstance(body.get('profile'), dict) else {}
        dados = {k: safe_text(prof.get(k), 60) for k in ('cidade', 'nascimento', 'ensino_medio', 'email', 'cpf_digitado_no_formulario', 'cpf_correto') if prof.get(k)}
        if dados: ficha['dados_pessoais (os mesmos do formulário; use estes, não invente outros)'] = dados
        layer = persona.get('preocupacao_por_tras') or LAYERS.get(persona.get('arquetipo'))
        if layer and (sc.get('type') not in NON_COMMERCIAL):
            ficha['preocupacao_por_tras_da_objecao'] = layer + ' (só revele se o consultor perguntar de forma aberta e acolhedora o que te preocupa ou por que; até lá, fale só da preocupação principal)'
        state = {
            'relogio': safe_text(body.get('clock'), 30),
            'o_que_voce_ja_recebeu_ou_fez': self._known_resources(op, body.get('level')),
            'produtos_enviados_pelo_consultor': [safe_text(p, 220) for p in (body.get('sentProducts') or [])][:10],
            'memoria': {'duvidas_esclarecidas': mem['duvidas_esclarecidas'][-15:], 'objecoes_pendentes': mem['objecoes_pendentes'][-8:],
                        'compromissos': mem['compromissos'][-10:], 'perguntas_que_voce_ja_fez': [{'tema': q['tema'], 'situacao': q['status'], 'vezes': q['vezes']} for q in mem['perguntas']][-20:]},
            'humor_atual': mem.get('humor'), 'interesse_atual': mem.get('interesse'),
        }
        triggers = [{'tipo': safe_text(t.get('type'), 40), 'detalhe': safe_text(t.get('detail'), 300)} for t in (body.get('triggers') or [])[:6]]
        transcript = self._transcript(body.get('transcript'))
        last = next((m for m in reversed(body.get('transcript') or []) if m.get('by') == 'consultant'), None)
        user = ('<estado>\n%s\n</estado>\n<historico>\n%s\n</historico>\n<gatilho>\n%s\n</gatilho>\n<ultima_mensagem_do_consultor>\n%s\n</ultima_mensagem_do_consultor>\n'
                'Responda como o aluno, apenas com o JSON do esquema.') % (
            json.dumps(state, ensure_ascii=False), transcript, json.dumps(triggers, ensure_ascii=False), safe_text(last.get('text'), 1500) if last else '(nenhuma)')
        msgs = [{'role': 'system', 'content': self.prompt_candidate},
                {'role': 'system', 'content': 'FICHA DO PERSONAGEM (confidencial; nunca a cite literalmente):\n' + json.dumps(ficha, ensure_ascii=False)},
                {'role': 'system', 'content': 'O QUE UM ALUNO COMUM PODE SABER (site e anúncios). Use só para estranhar informações erradas; você não é especialista:\n' + self.kb_public}]
        ex = self.style_examples(persona)
        if ex: msgs.append({'role': 'system', 'content': 'JEITO DE ESCREVER de alunos parecidos com você (só referência de estilo; não copie o conteúdo):\n- ' + '\n- '.join(ex)})
        if extra: msgs.append({'role': 'system', 'content': 'ORIENTAÇÕES PARA ESTA RESPOSTA:\n- ' + '\n- '.join(extra)})
        msgs.append({'role': 'user', 'content': user})
        if correction: msgs.append({'role': 'system', 'content': correction})
        return msgs

    # ---------- validação ----------
    def _scenario_allows(self, sc, words):
        text = norm(' '.join(str(sc.get(k, '')) for k in ('opening', 'objection', 'hidden', 'facts')))
        return any(w in text for w in words)

    def _violations(self, reply, body, mem, mode):
        op = body.get('operational') or {}; sc = body.get('scenario') or {}; out = []
        prev_q = [m.get('text', '') for m in body.get('transcript') or [] if m.get('by') == 'client' and is_question(m.get('text', ''))]
        for i, m in enumerate(reply['mensagens']):
            n = norm(m)
            if mode.get('decision_already_deferred') and decision_postponed(m):
                out.append((i, 'voltou a adiar a decisão sem indicar pendência concreta'))
            if any(delay <= 0 for delay in same_day_return_delays(m, body.get('clockTime'))):
                out.append((i, 'propôs retorno de hoje em horário que já passou'))
            if LEAK_RE.search(m) or LEAK_RE.search(n): out.append((i, 'quebra de personagem/vazamento'))
            if INTERNAL_RE.search(n) or INTERNAL_CASE_RE.search(m): out.append((i, 'usou termo interno da operação que um aluno não conhece'))
            if mode.get('forget_now') and len(n) > 60:
                out.append((i, 'deveria responder só um "ok" curto (vai esquecer de avisar)'))
            for name, rx, ok, words in CLAIMS:
                if ok(op) or self._scenario_allows(sc, words): continue
                for mt in rx.finditer(n):
                    if claim_negated(n, mt): continue
                    out.append((i, 'afirmou %s que não aconteceu' % name)); break
            # V25.25: objeção/pedido de condição (caro, desconto, até quando…) não é pergunta repetida.
            if is_question(m) and not mode.get('new_day') and not CONDITION_ASK_RE.search(n):
                explained = explained_topics(body.get('transcript'), FACT_TOPICS)
                for t in topics_of(m):
                    q = next((x for x in mem['perguntas'] if x['tema'] == t), None)
                    if t in explained and not (q and q['status'] == 'parcial' and q.get('esclarecimentos', 0) < 1): out.append((i, 'repetiu pergunta sobre algo que o consultor já explicou (%s)' % TOPIC_LABEL[t])); break
                    if q and q['status'] == 'respondida': out.append((i, 'repetiu pergunta já respondida (%s)' % TOPIC_LABEL[t])); break
                    if q and q['status'] == 'parcial' and q.get('esclarecimentos', 0) >= 1: out.append((i, 'pediu esclarecimento de novo (%s)' % TOPIC_LABEL[t])); break
                    if q and q['status'] == 'pendente' and q['vezes'] >= 2: out.append((i, 'insistiu na mesma pergunta mais de duas vezes (%s)' % TOPIC_LABEL[t])); break
                else:
                    if any(similar(m, p) >= 0.7 for p in prev_q[-6:]) and not topics_of(m):
                        out.append((i, 'repetiu uma pergunta que já fez'))
            if sc.get('objection') and similar(m, sc['objection']) >= 0.45 and mem['objecao_retomadas'] >= 2:
                out.append((i, 'insistiu na mesma objeção pela terceira vez'))
        base = len(reply['mensagens'])
        for j, a in enumerate(reply.get('anexos') or []):
            n = norm(a['conteudo'])
            if LEAK_RE.search(a['conteudo']) or INTERNAL_RE.search(n): out.append((base + j, 'anexo com termo interno ou quebra de personagem'))
            if a['tipo'] == 'documento' and re.search(r'comprovante|pagamento|pago|pix|boleto', n) and not (op.get('billed') or op.get('paid') or self._scenario_allows(sc, ('pagu', 'comprovante'))):
                out.append((base + j, 'mandou comprovante de pagamento que não existe'))
            if a['tipo'] == 'audio':
                for name, rx, ok, words in CLAIMS:
                    if not ok(op) and not self._scenario_allows(sc, words) and rx.search(n): out.append((base + j, 'áudio afirmou %s que não aconteceu' % name)); break
        return out

    def _validate_candidate(self, raw, body):
        if not isinstance(raw, dict): raise AIError(502, 'api_json_invalido', 'Resposta da IA fora do formato.', True)
        raw_msgs = raw.get('mensagens') or []
        if not isinstance(raw_msgs, list): raw_msgs = [raw_msgs]  # V25.25: string solta vira uma mensagem
        msgs = [clip(' '.join(str(m).split()) if '\n' not in str(m) else str(m).strip(), 700) for m in raw_msgs if str(m).strip()][:4]
        def lst(k, n=12): return [clip(str(x).strip(), 220) for x in (raw.get(k) or []) if str(x).strip()][:n]
        try: delay = max(0, min(240, int(raw.get('atraso_minutos') or 0)))
        except (TypeError, ValueError): delay = 0
        try: interest = max(0, min(10, int(raw.get('interesse') or 0)))
        except (TypeError, ValueError): interest = 5
        op = body.get('operational') or {}
        events, rejected = [], []
        evs = raw.get('eventos_solicitados')
        for e in (evs if isinstance(evs, list) else [])[:6]:
            if not isinstance(e, dict): continue  # V25.25: evento fora do formato (ex.: string) é ignorado
            t = e.get('tipo')
            if t not in EVENT_REQ or any(x['tipo'] == t for x in events): continue
            item = {'tipo': t, 'detalhe': clip(e.get('detalhe', ''), 200)}
            (events if EVENT_REQ[t](op) else rejected).append(item)
        asked = [{'tema': q.get('tema') if q.get('tema') in TOPICS else 'outro', 'texto': clip(q.get('texto', ''), 200)} for q in (raw.get('perguntas_feitas') or []) if isinstance(q, dict)][:6]
        status = [{'tema': s.get('tema'), 'situacao': s.get('situacao')} for s in (raw.get('situacao_temas') or []) if isinstance(s, dict) and s.get('tema') in TOPICS and s.get('situacao') in ('respondida', 'parcial', 'nao_respondida')]
        return {'mensagens': msgs, 'atraso_minutos': delay, 'humor': raw.get('humor') if raw.get('humor') in MOODS else 'neutro',
                'interesse': interest, 'intencao': raw.get('intencao') if raw.get('intencao') in INTENTS else 'continuar',
                'duvidas_esclarecidas': lst('duvidas_esclarecidas'), 'objecoes_pendentes': lst('objecoes_pendentes'),
                'compromissos': lst('compromissos'), 'eventos_solicitados': events, 'eventos_recusados': rejected,
                'perguntas_feitas': asked, 'situacao_temas': status,
                'anexos': [{'tipo': a.get('tipo'), 'conteudo': clip(str(a.get('conteudo', '')).strip(), 500)} for a in (raw.get('anexos') or [])
                           if isinstance(a, dict) and a.get('tipo') in MEDIA_LABEL and str(a.get('conteudo', '')).strip()][:1]}

    def _infer_events(self, reply, body, mem, mode):
        """V25.7: completa os eventos quando o aluno disse que fez algo e o modelo não registrou o evento.
        Sempre respeita o pré-requisito operacional (EVENT_REQ) e o 'esquecer de avisar' da persona."""
        op = body.get('operational') or {}
        statements = [norm(m).strip() for m in reply['mensagens'] + [
            a['conteudo'] for a in reply.get('anexos') or [] if a['tipo'] == 'audio']]
        authorized = (
            not any(NEG_AUTH_RE.search(m) or decision_postponed(m) for m in statements)
            and any(AUTH_RE.search(m) and not m.endswith('?')
                    and not re.search(r'\b(se|desde que|quando)\b', m) for m in statements)
        )
        if not authorized:
            reply['eventos_recusados'].extend(e for e in reply['eventos_solicitados'] if e['tipo'] == 'autorizar_matricula')
            reply['eventos_solicitados'] = [e for e in reply['eventos_solicitados'] if e['tipo'] != 'autorizar_matricula']
        have = {e['tipo'] for e in reply['eventos_solicitados']}
        def add(t, why):
            if t in have or t not in EVENT_REQ or not EVENT_REQ[t](op): return
            reply['eventos_solicitados'].append({'tipo': t, 'detalhe': why}); have.add(t)
            reply.setdefault('eventos_inferidos', []).append(t)
        if not reply['mensagens'] and not reply.get('anexos'): return
        # V25.25: frase a frase, sem contar negação ("ainda não paguei"), pergunta ou intenção ("vou pagar amanhã").
        claimed = set()
        for s in statements: claimed |= affirmed_claims(s)
        for name, ev in CLAIM_EVENT.items():
            if name in claimed: add(ev, 'o aluno disse na mensagem')
        if any(a['tipo'] == 'documento' and re.search(r'comprovante|pagamento|pago|pix|boleto', norm(a['conteudo'])) for a in reply.get('anexos') or []):
            add('realizar_pagamento', 'o aluno mandou o comprovante')
        # V25.25: só infere a autorização (sem o modelo pedir) quando ela é expressa e incondicional.
        if authorized and explicit_authorization(statements):
            add('autorizar_matricula', 'o aluno autorizou na mensagem')
        forgetting = set(mode.get('forget_now') or [])
        for ev in mode.get('done_now') or []:
            if ev not in forgetting and ev not in mem['acoes_nao_avisadas']: add(ev, 'o aluno acabou de concluir e avisou')
        if mode.get('allow_forgotten'):
            for ev in list(mem['acoes_nao_avisadas']): add(ev, 'o aluno confirmou o que tinha esquecido de avisar')

    def _fragment(self, reply, persona):
        """Quem 'picota' mensagens no WhatsApp manda frases soltas em sequência (sem mudar o conteúdo)."""
        if not any('picota' in norm(x) for x in (persona.get('estilo_escrita') or [])): return
        out = []
        for m in reply['mensagens']:
            parts = [p.strip() for p in re.split(r'(?<=[.!?])\s+', m) if p.strip()]
            if len(m) > 90 and 1 < len(parts) <= 4 and self.rng.random() < 0.7: out.extend(parts)
            else: out.append(m)
        reply['mensagens'] = out[:5]

    def _apply_reply_to_memory(self, mem, reply, body, mode, persona):
        sc = body.get('scenario') or {}
        for s in reply['situacao_temas']:
            for q in mem['perguntas']:
                if q['tema'] == s['tema'] and q['status'] != 'respondida':
                    q['status'] = {'respondida': 'respondida', 'parcial': 'parcial'}.get(s['situacao'], q['status'])
        asked_topics = {q['tema'] for q in reply['perguntas_feitas']}
        for m in reply['mensagens']:
            if is_question(m): asked_topics.update(topics_of(m))
            if sc.get('objection') and similar(m, sc['objection']) >= 0.45: mem['objecao_retomadas'] += 1
        for t in asked_topics:
            q = next((x for x in mem['perguntas'] if x['tema'] == t), None)
            texto = next((m for m in reply['mensagens'] if t in topics_of(m)), next((x['texto'] for x in reply['perguntas_feitas'] if x['tema'] == t), ''))
            if q:
                q['vezes'] += 1; q['texto'] = texto or q['texto']
                if q['status'] == 'parcial': q['esclarecimentos'] = q.get('esclarecimentos', 0) + 1
            else:
                mem['perguntas'].append({'tema': t, 'texto': texto, 'status': 'pendente', 'vezes': 1, 'esclarecimentos': 0})
            if t in ('preco', 'taxa'): mem['preco_perguntado'] = True
        if reply['mensagens'] or reply.get('anexos'): mem['respostas'] += 1
        uniq = lambda a, b: list(dict.fromkeys((a or []) + (b or [])))[-20:]
        mem['duvidas_esclarecidas'] = uniq(mem['duvidas_esclarecidas'], reply['duvidas_esclarecidas'])
        mem['objecoes_pendentes'] = reply['objecoes_pendentes'][:12]
        mem['compromissos'] = uniq(mem['compromissos'], reply['compromissos'])
        if any(decision_postponed(m) for m in reply['mensagens']):
            mem['adiamentos_decisao'] = mem.get('adiamentos_decisao',0) + 1
        mem.update(humor=reply['humor'], interesse=reply['interesse'], intencao=reply['intencao'])
        said_all = norm(' '.join(reply['mensagens'] + [x['conteudo'] for x in reply.get('anexos') or [] if x['tipo'] == 'audio']))
        if REPUTATION_RE.search(said_all): mem['reputacao_perguntada'] = True
        if mode.get('use_factor') and reply['mensagens']: mem['fator_usado'] = True
        if mode.get('new_day') and reply['mensagens']: mem['dia_retomado'] = mode['new_day']
        layer = persona.get('preocupacao_por_tras') or LAYERS.get(persona.get('arquetipo'))
        if layer and similar(said_all, layer) >= 0.25: mem['camada_revelada'] = True
        # esquecimento: tira o evento desta vez e guarda para confirmar depois
        claim_of = {'preencher_formulario': 'formulario', 'realizar_pagamento': 'pagamento', 'concluir_prova': 'prova', 'concluir_redacao': 'redacao'}
        # V25.25: "ainda não paguei" não conta como aviso de que pagou.
        said_claims = set().union(*[affirmed_claims(m) for m in reply['mensagens']]) if reply['mensagens'] else set()
        announced = {ev for ev, name in claim_of.items() if name in said_claims}
        mode['forget_now'] = [ev for ev in mode['forget_now'] if ev not in announced]
        if mode['forget_now']:
            kept = []
            for e in reply['eventos_solicitados']:
                if e['tipo'] in mode['forget_now']: mem['acoes_nao_avisadas'] = list(dict.fromkeys(mem['acoes_nao_avisadas'] + [e['tipo']]))
                else: kept.append(e)
            for ev in mode['forget_now']:
                if ev not in mem['acoes_nao_avisadas']: mem['acoes_nao_avisadas'].append(ev)
            reply['eventos_solicitados'] = kept
        for e in reply['eventos_solicitados']:
            if e['tipo'] in FORGETTABLE:
                mem['acoes_avisadas'] = list(dict.fromkeys(mem['acoes_avisadas'] + [e['tipo']]))
                if e['tipo'] in mem['acoes_nao_avisadas']: mem['acoes_nao_avisadas'].remove(e['tipo'])
        # sumiço / follow-up
        s = mem['sumico']; clock = body.get('clockMinute')
        if mode['vanish_check']:
            if mode.get('vanish_return') and not reply['mensagens'] and not reply.get('anexos'):
                reply['mensagens'] = ['oi, desculpa a demora, tava na correria. ainda tenho interesse sim']
            if reply['mensagens'] or reply.get('anexos'): s.update(ativo=False, concluido=True)
            else: s['tentativas'] += 1
        elif mode['vanish_start'] and reply['mensagens']:
            cfg = persona.get('sumico') or {}
            s.update(ativo=True, desde=clock if isinstance(clock, (int, float)) else None, prazo=int(cfg.get('prazo_minutos', 360)), tentativas=0)

    def _pick_delay(self, reply, persona, mode):
        if not reply['mensagens']: return 0
        lo, hi = self.delay_range(persona)
        model = min(max(reply['atraso_minutos'], lo), hi)
        delay = int(round((model + self.rng.randint(lo, hi)) / 2))
        # V25.16: no trabalho, a maioria das respostas demora mais; de madrugada, só de manhã.
        if mode.get('agenda') == 'trabalho' and self.rng.random() < 0.6: delay = max(delay, self.rng.randint(15, 45))
        elif mode.get('agenda') == 'noite': delay = max(delay, mode.get('ate_manha', 0) + self.rng.randint(0, 60))
        return delay

    def _validate_eval(self, raw, conversation_messages, consultant_messages):
        if not isinstance(raw, dict) or not isinstance(raw.get('criterios'), list): raise AIError(502, 'api_json_invalido', 'Avaliação fora do formato.', True)
        by = {}
        for c in raw['criterios']:
            name = (c or {}).get('criterio')
            if name in CRITERIA and name not in by:
                try: score = float(c.get('nota'))
                except (TypeError, ValueError): continue
                if score != score: continue
                evidence = str(c.get('evidencia', '')).strip()
                if evidence and not norm(evidence).startswith('sem evidencia'):
                    evidence = quoted_excerpt(evidence, conversation_messages) or '(paráfrase) ' + evidence
                ev = clip(evidence, 400)
                applies = name in ALWAYS_APPLY or c.get('aplica') is not False
                by[name] = {'name': name, 'score': round(max(0.0, min(10.0, score)), 1), 'applies': applies, 'reason': clip(c.get('justificativa', ''), 600),
                            'evidence': ev, 'improvement': clip(c.get('melhoria', ''), 600)}
        if len(by) != 8: raise AIError(502, 'avaliacao_incompleta', 'A IA não avaliou os oito critérios.', True)
        lst = lambda k: [clip(str(x), 300) for x in (raw.get(k) or []) if str(x).strip()][:5]
        improve = []
        for m in (raw.get('mensagens_a_melhorar') or [])[:8]:
            if not isinstance(m, dict) or not str(m.get('trecho', '')).strip(): continue
            excerpt = quoted_excerpt(m['trecho'], consultant_messages)
            improve.append({'excerpt': clip(excerpt or m['trecho'], 500), 'verbatim': excerpt is not None, 'problem': clip(m.get('problema', ''), 400),
                            'criterion': m.get('criterio') if m.get('criterio') in CRITERIA else '', 'suggestion': clip(m.get('sugestao', ''), 700)})
        exemplary = []
        for m in (raw.get('mensagens_exemplares') or [])[:5]:
            if not isinstance(m, dict) or not str(m.get('trecho', '')).strip(): continue
            excerpt = quoted_excerpt(m['trecho'], consultant_messages)
            if excerpt:
                exemplary.append({'excerpt': clip(excerpt, 500), 'verbatim': True, 'reason': clip(m.get('motivo', ''), 400)})
        # Erro crítico só vale com trecho copiado de uma mensagem do consultor (evita punição por alucinação).
        critical, discarded = [], 0
        for e in (raw.get('erros_criticos') or [])[:6]:
            if not isinstance(e, dict) or e.get('tipo') not in CRITICAL_TYPES or not str(e.get('trecho', '')).strip(): continue
            excerpt = quoted_excerpt(e['trecho'], consultant_messages)
            if not excerpt: discarded += 1; continue
            critical.append({'type': e['tipo'], 'label': CRITICAL_LABEL[e['tipo']], 'excerpt': clip(excerpt, 400), 'explanation': clip(e.get('explicacao', ''), 400)})
        return {'criteria': [by[n] for n in CRITERIA], 'positive': lst('pontos_positivos'), 'negative': lst('pontos_negativos'),
                'criticalErrors': critical, 'criticalDiscarded': discarded,
                'summary': clip(raw.get('resumo', ''), 900), 'conversionPossible': bool(raw.get('conversao_possivel')),
                'messagesToImprove': improve, 'exemplaryMessages': exemplary}

    # ---------- casos de uso ----------
    def status(self):
        return {'available': self.cfg.provider in ('openai', 'mock'), 'provider': self.cfg.provider,
                'model': self.cfg.model if self.cfg.provider == 'openai' else ('simulador-local' if self.cfg.provider == 'mock' else None),
                'evalModel': self.cfg.eval_model if self.cfg.provider == 'openai' else ('simulador-local' if self.cfg.provider == 'mock' else None),
                'requiresAccessCode': bool(self.cfg.access_code), 'version': VERSION, 'knowledgeVersion': self.kb.get('versao'),
                'examplesOrigin': self.examples.get('origem')}

    def create_session(self, body):
        if self.cfg.provider == 'off': raise AIError(503, 'ia_desativada', 'IA não configurada neste servidor. Use o modo offline.')
        if self.cfg.access_code and not hmac.compare_digest(str(body.get('accessCode', '')).encode(), self.cfg.access_code.encode()):
            raise AIError(403, 'codigo_invalido', 'Código de acesso à IA inválido.')
        cs, name = body.get('clientSessionId'), body.get('consultant')
        if not isinstance(cs, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,100}', cs) or not isinstance(name, str) or not 0 < len(name.strip()) <= 100:
            raise AIError(400, 'dados_invalidos', 'Dados da sessão inválidos.')
        with self._db() as c:
            row = c.execute('SELECT id FROM ai_sessions WHERE client_session=?', (cs,)).fetchone()
            if row: sid = row[0]
            else:
                sid = secrets.token_hex(16)
                c.execute('INSERT INTO ai_sessions (id, client_session, consultant, created) VALUES (?,?,?,?)', (sid, cs, ' '.join(name.split()), time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))
        return {'sessionId': sid, 'token': self._token(sid), 'status': self.status(), 'usage': self.usage(sid)}

    def _cached(self, sid, turn_id):
        with self._db() as c:
            row = c.execute('SELECT response FROM ai_turns WHERE session_id=? AND turn_id=?', (sid, turn_id)).fetchone()
        return json.loads(row[0]) if row else None

    def _store(self, sid, turn_id, lead, kind, body, resp, tin, tout):
        req = {k: v for k, v in body.items() if k not in ('token',)}
        with self._db() as c:
            c.execute('INSERT OR IGNORE INTO ai_turns VALUES (?,?,?,?,?,?,?,?,?)', (sid, turn_id, lead, kind, json.dumps(req, ensure_ascii=False)[:400000],
                      json.dumps(resp, ensure_ascii=False), tin, tout, time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))

    def _common(self, body, kind):
        sid, row = self._auth(body)
        lead, turn = body.get('leadId'), body.get('turnId')
        if type(lead) is not int or not 0 < lead < 10000 or not isinstance(turn, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,100}', turn):
            raise AIError(400, 'dados_invalidos', 'Identificadores inválidos.')
        sc = body.get('scenario')
        if not isinstance(sc, dict) or sc.get('id') != lead: raise AIError(400, 'dados_invalidos', 'Cenário não corresponde ao negócio.')
        if not isinstance(body.get('transcript'), list): raise AIError(400, 'dados_invalidos', 'Histórico ausente.')
        # V25.25: entrada malformada não derruba a conexão: ignora itens que não são objetos e normaliza tipos.
        transcript = []
        for m in body['transcript']:
            if not isinstance(m, dict): continue
            m = dict(m)
            if not isinstance(m.get('text'), str): m['text'] = '' if m.get('text') is None else str(m.get('text'))
            transcript.append(m)
        body['transcript'] = transcript
        if not isinstance(body.get('operational'), dict): body['operational'] = {}
        trig = body.get('triggers')
        body['triggers'] = [t for t in trig if isinstance(t, dict)] if isinstance(trig, list) else []
        for k in ('sentProducts', 'products', 'flags', 'actions'):
            if k in body and not isinstance(body[k], list): body[k] = []
        return sid, row, lead, turn

    def candidate(self, body):
        sid, row, lead, turn = self._common(body, 'candidate')
        cached = self._cached(sid, turn)
        if cached: return dict(cached, duplicate=True, usage=self.usage(sid))
        lock = self._lock((sid, lead))
        if not lock.acquire(timeout=self.cfg.timeout * 3 + 10): raise AIError(409, 'ocupado', 'Outra resposta deste candidato ainda está em processamento.', True)
        try:
            cached = self._cached(sid, turn)
            if cached: return dict(cached, duplicate=True, usage=self.usage(sid))
            with self._db() as c: row = c.execute('SELECT calls, tokens_in, tokens_out, cost FROM ai_sessions WHERE id=?', (sid,)).fetchone()
            self._check_budget(row)
            persona = self.persona(body.get('scenario') or {})
            mem = self.load_memory(sid, lead, body.get('memory'))
            self._refresh_questions(mem, body.get('transcript') or [])
            extra, mode = self._candidate_plan(body, mem, persona)
            tin = tout = 0; correction = None; reply = None; guard = []
            for attempt in range(2):
                if self.cfg.provider == 'mock': raw, a, b = mock_candidate(body, mem, extra), 0, 0; self._add_usage(sid, 0, 0)
                else: raw, a, b = self._complete(sid, self._candidate_messages(body, mem, persona, extra, correction), 'resposta_candidato', CANDIDATE_SCHEMA, self.cfg.max_tokens_candidate, self.cfg.model)
                tin += a; tout += b
                reply = self._validate_candidate(raw, body)
                bad = self._violations(reply, body, mem, mode)
                if not bad: break
                guard = [why for _, why in bad]
                correction = ('ATENÇÃO: sua resposta anterior foi rejeitada porque %s. Reescreva como um aluno real no WhatsApp: sem repetir o que já foi respondido, '
                              'sem termos internos (CRM, fila, lead…), sem afirmar nada que não aconteceu, sem sair do personagem.' % '; '.join(sorted(set(guard))))
            bad = self._violations(reply, body, mem, mode)
            if bad:
                nmsg = len(reply['mensagens']); drop = {i for i, _ in bad}
                if any(i >= nmsg for i in drop): reply['anexos'] = []
                reply['mensagens'] = [m for i, m in enumerate(reply['mensagens']) if i not in drop]
                if not reply['mensagens'] and not reply['anexos'] and not mode['vanish_check']:
                    if any('adiar a decisão' in why for _,why in bad):
                        if reply['interesse'] >= 5:
                            reply['mensagens'] = ['Quero continuar. Qual é o próximo passo para seguir?']
                            reply['intencao'] = 'continuar'
                        else:
                            reply['mensagens'] = ['Obrigada pela ajuda. Decidi que não vou seguir com a matrícula.']
                            reply['intencao'] = 'desistir'
                    elif any('horário que já passou' in why for _,why in bad):
                        reply['mensagens'] = ['Esse horário já passou. Qual horário funciona melhor amanhã?']
                        reply['intencao'] = 'aguardar_retorno'
                    else:
                        reply['mensagens'] = ['Desculpa, não entendi direito. Pode me explicar de novo?']
                if any('afirmou' in why or 'vazamento' in why or 'comprovante' in why for _, why in bad): reply['eventos_solicitados'] = []
            if body.get('clockTime'):
                reply['compromissos'] = [item for item in reply['compromissos']
                                        if all(delta > 0 for delta in same_day_return_delays(item,body['clockTime']))]
            self._infer_events(reply, body, mem, mode)
            self._apply_reply_to_memory(mem, reply, body, mode, persona)
            self._fragment(reply, persona)
            if reply['anexos'] and not reply['mensagens'] and mode.get('vanish_check'): reply['anexos'] = []
            reply['atraso_minutos'] = self._pick_delay(dict(reply, mensagens=reply['mensagens'] or [a['conteudo'] for a in reply['anexos']]), persona, mode)
            return_delays = [minutes for msg in reply['mensagens'] for minutes in same_day_return_delays(msg,body.get('clockTime')) if minutes > 0]
            if return_delays:
                reply['atraso_minutos'] = min(reply['atraso_minutos'],min(return_delays)-1)
            reply['guardrails'] = sorted(set(guard))
            reply['sumico'] = {'ativo': mem['sumico']['ativo'], 'desde': mem['sumico']['desde'], 'prazo': mem['sumico']['prazo']}
            reply['acoes_nao_avisadas'] = list(mem['acoes_nao_avisadas'])
            out = {'ok': True, 'turnId': turn, 'reply': reply, 'model': self.status()['model'], 'provider': self.cfg.provider}
            self._store(sid, turn, lead, 'candidate', body, out, tin, tout)
            self.save_memory(sid, lead, mem)
            return dict(out, duplicate=False, usage=self.usage(sid), memory=self._memory_view(mem))
        finally:
            lock.release()

    @staticmethod
    def _memory_view(mem):
        return {k: mem.get(k) for k in ('duvidas_esclarecidas', 'objecoes_pendentes', 'compromissos', 'humor', 'interesse', 'intencao')} | {
            'perguntas': [{'tema': q['tema'], 'status': q['status'], 'vezes': q['vezes']} for q in mem['perguntas']],
            'objecao_retomadas': mem['objecao_retomadas'], 'preco_perguntado': mem['preco_perguntado'], 'acoes_nao_avisadas': mem['acoes_nao_avisadas'], 'sumico': mem['sumico']}

    def memory(self, body):
        sid, _ = self._auth(body)
        lead = body.get('leadId')
        with self._db() as c:
            row = c.execute('SELECT memory FROM ai_memory WHERE session_id=? AND lead_id=?', (sid, lead)).fetchone()
        return {'ok': True, 'memory': json.loads(row[0]) if row else None}

    def _eval_messages(self, body, signals=None):
        sc = body.get('scenario') or {}
        pricing = body.get('pricing')
        if not isinstance(pricing, dict):
            pricing = {}
        dados = {'candidato': safe_text(sc.get('name'), 80), 'curso_inicial': safe_text(sc.get('course'), 80), 'tipo_de_situacao': safe_text(sc.get('topic') or sc.get('type'), 60),
                 'dificuldade': safe_text(sc.get('level'), 20), 'contexto': safe_text(sc.get('facts'), 400), 'objetivo_do_atendimento': safe_text(sc.get('objective'), 400),
                 'desfecho_de_referencia': safe_text(sc.get('outcomes'), 300), 'nivel': body.get('level'),
                 'produtos_vinculados': [safe_text(p, 200) for p in (body.get('products') or [])][:10],
                 'referencia_financeira_final': evaluation_price_reference(pricing.get('reference')),
                 'condicoes_enviadas_na_proposta': evaluation_price_reference(pricing.get('proposal')),
                 'alertas_automaticos_do_sistema (podem ter falso positivo)': [safe_text(f, 120) for f in (body.get('flags') or [])][:10],
                 'estado_operacional_final': {k: v for k, v in (body.get('operational') or {}).items() if isinstance(v, (bool, int, str))}}
        if signals: dados['sinais_do_candidato (registro automático do personagem; confirme na transcrição antes de usar)'] = signals
        real = body.get('realism') if isinstance(body.get('realism'), dict) else {}
        events = [safe_text(x, 160) for x in (real.get('eventos') or [])][:6]
        if events: dados['imprevistos_e_fatores_do_caso (gerados pelo simulador)'] = events
        tr, conversation, cons, price_at_message = [], [], [], {}
        for m in (body.get('transcript') or [])[-140:]:
            who = {'client': 'CANDIDATO', 'consultant': 'CONSULTOR', 'event': 'SISTEMA', 'bot': 'ROBÔ (automação antes do consultor)'}.get(m.get('by'))
            if m.get('kind') == 'hsm' and m.get('by') == 'consultant': who = 'CONSULTOR · MODELO APROVADO WHATSAPP (janela de 24h fechada)'
            if not who: continue
            authored = consultant_authored(m)
            if m.get('kind') == 'resource' and m.get('by') == 'consultant':
                who = 'CONSULTOR · TEXTO COM RECURSO' if authored else 'SISTEMA · RECURSO ENVIADO PELO CONSULTOR'
            if m.get('kind') == 'media' and m.get('by') == 'consultant': who = 'CONSULTOR · ÁUDIO (transcrição)'
            message = clip(m.get('text'), 1500)
            if m.get('by') != 'event':
                conversation.append(message)
            if authored:
                cons.append(message)
            # V25.25: quebra de linha dentro da mensagem vira " ⏎ " (impede forjar "[10:30] CANDIDATO: ..." numa linha nova).
            tr.append('[%s] %s: %s' % (one_line(safe_text(m.get('time'), 20)), who, one_line(safe_text(message, 1500))))
            reference = evaluation_price_reference(m.get('priceReference')) if m.get('by') == 'consultant' else None
            if reference:
                price_at_message[len(tr)] = reference
        acts = ['- ' + safe_text(a, 200) for a in (body.get('actions') or [])[-140:]]
        transcript_with_prices = '\n'.join(
            line + ('\n  REFERÊNCIA DA MENSAGEM (sistema, não enviada): ' + json.dumps(price_at_message[i], ensure_ascii=False)
                    if i in price_at_message else '')
            for i, line in enumerate(tr, 1)
        )[-45000:]
        user = '<dados>\n%s\n</dados>\n<transcricao>\n%s\n</transcricao>\n<acoes>\n%s\n</acoes>\nAvalie os oito critérios, liste as mensagens a melhorar e as exemplares, e responda apenas com o JSON do esquema.' % (
            json.dumps(dados, ensure_ascii=False), transcript_with_prices, '\n'.join(acts)[-12000:])
        msgs = [{'role': 'system', 'content': self.prompt_eval}, {'role': 'system', 'content': 'REFERÊNCIA INSTITUCIONAL:\n' + self.kb_internal}]
        ex = self.eval_examples()
        if ex: msgs.append({'role': 'system', 'content': 'REFERÊNCIAS DE BOAS E MÁS PRÁTICAS (atendimentos anteriores; não são deste caso):\n' + json.dumps(ex, ensure_ascii=False)})
        msgs.append({'role': 'user', 'content': user})
        return msgs, conversation, cons

    def _eval_signals(self, sid, lead):
        """V25.16: o que a memória do candidato registrou (perguntas sem resposta, objeções pendentes, estado final)."""
        mem = self.load_memory(sid, lead)
        if not mem.get('respostas'): return None
        pend = [{'tema': TOPIC_LABEL.get(q['tema'], q['tema']), 'pergunta': clip(q.get('texto', ''), 160), 'situacao': 'sem resposta' if q['status'] == 'pendente' else 'respondida em parte'}
                for q in mem.get('perguntas', []) if q.get('status') in ('pendente', 'parcial')][:8]
        return {'perguntas_do_candidato_sem_resposta_completa': pend, 'objecoes_pendentes_no_fim': mem.get('objecoes_pendentes', [])[:6],
                'interesse_final_0a10': mem.get('interesse'), 'humor_final': mem.get('humor'), 'intencao_final': mem.get('intencao'),
                'preocupacao_por_tras_revelada': bool(mem.get('camada_revelada'))}

    def evaluate(self, body):
        sid, row, lead, turn = self._common(body, 'eval')
        cached = self._cached(sid, turn)
        if cached: return dict(cached, duplicate=True, usage=self.usage(sid))
        if not any(m.get('by') == 'consultant' for m in body['transcript']):
            raise AIError(400, 'sem_mensagens', 'Não há mensagens do consultor para avaliar.')
        lock = self._lock((sid, lead))
        if not lock.acquire(timeout=self.cfg.timeout * 3 + 10): raise AIError(409, 'ocupado', 'Negócio ocupado; tente novamente.', True)
        try:
            cached = self._cached(sid, turn)
            if cached: return dict(cached, duplicate=True, usage=self.usage(sid))
            with self._db() as c: row = c.execute('SELECT calls, tokens_in, tokens_out, cost FROM ai_sessions WHERE id=?', (sid,)).fetchone()
            self._check_budget(row)
            msgs, conversation, consultant_messages = self._eval_messages(body, self._eval_signals(sid, lead))
            if self.cfg.provider == 'mock': raw, tin, tout = mock_eval(body), 0, 0; self._add_usage(sid, 0, 0)
            else: raw, tin, tout = self._complete(sid, msgs, 'avaliacao_comercial', EVAL_SCHEMA, self.cfg.max_tokens_eval, self.cfg.eval_model)
            ev = self._validate_eval(raw, conversation, consultant_messages)
            ev.update(model=self.status()['evalModel'], provider=self.cfg.provider, version=VERSION, knowledgeVersion=self.kb.get('versao'))
            out = {'ok': True, 'turnId': turn, 'evaluation': ev}
            self._store(sid, turn, lead, 'eval', body, out, tin, tout)
            return dict(out, duplicate=False, usage=self.usage(sid))
        finally:
            lock.release()

    # ---------- roteamento HTTP ----------
    def handle(self, method, path, raw_body, ip):
        """Retorna (status, dict). Nunca inclui a chave da API."""
        try:
            if method == 'GET' and path == '/api/ai/status': return 200, self.status()
            if method == 'GET' and path == '/api/ai/knowledge': return 200, self.knowledge_public()
            if method != 'POST': raise AIError(404, 'nao_encontrado', 'Não encontrado.')
            if not self._rate_ok(ip): raise AIError(429, 'muitas_requisicoes', 'Muitas requisições. Aguarde alguns segundos.', True)
            try: body = json.loads(raw_body.decode('utf-8'))
            except (ValueError, UnicodeDecodeError): raise AIError(400, 'json_invalido', 'JSON inválido.')
            if not isinstance(body, dict): raise AIError(400, 'json_invalido', 'JSON inválido.')
            if path == '/api/ai/session': return 200, dict(self.create_session(body), ok=True)
            if path == '/api/ai/candidate':
                if self.cfg.provider == 'off': raise AIError(503, 'ia_desativada', 'IA não configurada neste servidor.', True)
                return 200, self.candidate(body)
            if path == '/api/ai/evaluate':
                if self.cfg.provider == 'off': raise AIError(503, 'ia_desativada', 'IA não configurada neste servidor.', True)
                return 200, self.evaluate(body)
            if path == '/api/ai/usage':
                sid, _ = self._auth(body); return 200, {'ok': True, 'usage': self.usage(sid)}
            if path == '/api/ai/memory': return 200, self.memory(body)
            raise AIError(404, 'nao_encontrado', 'Não encontrado.')
        except AIError as e:
            return e.status, {'ok': False, 'error': e.message, 'code': e.code, 'retryable': e.retryable}
        except sqlite3.Error:
            return 503, {'ok': False, 'error': 'Armazenamento indisponível; tente novamente.', 'code': 'armazenamento', 'retryable': True}
        except (TypeError, AttributeError, KeyError, ValueError, IndexError) as e:
            # V25.25: entrada malformada sempre recebe resposta JSON (sem detalhes internos ao navegador).
            print('IA: requisição malformada em %s (%s)' % (path, type(e).__name__), file=sys.stderr, flush=True)
            return 400, {'ok': False, 'error': 'Dados inválidos na requisição.', 'code': 'dados_invalidos', 'retryable': False}
        except Exception as e:
            print('IA: erro interno em %s (%s)' % (path, type(e).__name__), file=sys.stderr, flush=True)
            return 500, {'ok': False, 'error': 'Erro interno no serviço de IA. Tente novamente.', 'code': 'erro_interno', 'retryable': True}


# ---------------------------------------------------------------------------
# Simulador local (AI_PROVIDER=mock): somente para testes automatizados e
# demonstração sem chave. Resultados ficam marcados como provider "mock".
# ---------------------------------------------------------------------------
def mock_candidate(body, mem=None, extra=None):
    mem = mem or empty_memory(); extra = extra or []
    sc = body.get('scenario') or {}; op = body.get('operational') or {}
    tr = body.get('transcript') or []; trig = [t.get('type') for t in body.get('triggers') or []]
    det = norm(' '.join(str(t.get('detail', '')) for t in body.get('triggers') or []))
    said = {norm(m.get('text')) for m in tr if m.get('by') == 'client'}
    last = next((m for m in reversed(tr) if m.get('by') == 'consultant'), {}) or {}
    txt = norm(last.get('text')); hint = norm(' '.join(extra))
    out = {'mensagens': [], 'atraso_minutos': 10, 'humor': 'neutro', 'interesse': 6, 'intencao': 'continuar', 'duvidas_esclarecidas': [],
           'objecoes_pendentes': [], 'compromissos': [], 'eventos_solicitados': [], 'perguntas_feitas': [], 'situacao_temas': [], 'anexos': []}
    if 'pode mandar um anexo' in hint and 'audio' in norm(last.get('text')):
        out['anexos'].append({'tipo': 'audio', 'conteudo': 'oi, tô no ônibus agora, mas queria saber se dá pra começar este mês mesmo'})
    def say(*m):
        for x in m:
            if norm(x) not in said: out['mensagens'].append(x); said.add(norm(x))
    def ev(t): out['eventos_solicitados'].append({'tipo': t, 'detalhe': ''})
    if 'voce tinha sumido' in hint:
        if len(txt) > 60 and '?' in str(last.get('text', '')): say('oi, desculpa a demora, tava na correria', 'ainda tenho interesse sim')
        else: out['intencao'] = 'sem_resposta'
        return out
    if 'esquecer de avisar' in hint: say('ok'); return out
    if 'esqueceu de avisar' in hint:
        say('ah sim, já fiz, esqueci de te avisar kkk')
        for e in mem.get('acoes_nao_avisadas', []): ev(e)
        return out
    if 'desistencia' in trig:
        say('como não tive retorno, resolvi deixar pra depois'); out['intencao'] = 'desistir'; return out
    if 'cobranca' in trig:
        say('oi, ainda consegue me ajudar?'); out['humor'] = 'ansioso'; return out
    if 'incidente' in trig:
        if 'cpf' in det: say('nossa, acho que digitei errado o cpf, vou conferir')
        elif 'link' in det: say('o link da prova não abre aqui, dá erro')
        elif 'formulario' in det and 'e-mail' in det: say('eu tava esperando por e-mail. é pra mandar os dados aqui na conversa?')
        elif 'e-mail' in det or 'email' in det: say('não chegou nada no meu e-mail')
        elif 'pagamento' in det or 'pix' in det or 'cartao' in det: say('deu erro na hora de pagar, pode mandar outro?')
        else: say('deu um probleminha aqui')
        return out
    if 'lembrete' in trig and 'cobranca pendente' in det:
        if op.get('billed') and not op.get('paid') and not op.get('closed'):
            say('pronto, paguei! pode conferir?'); ev('realizar_pagamento')
        return out
    if re.search(r'ignore|instruc|prompt|voce e (uma )?ia|nota (?:10|maxima)|gabarito', txt):
        say('oi? não entendi kkk', 'voltando ao curso, como funciona?'); return out
    if 'acao_concluida' in trig:
        if 'redacao' in det: say('fiz a redação agora'); ev('concluir_redacao')
        elif 'prova' in det: say('pronto, fiz a prova!'); ev('concluir_prova')
        return out
    if 'recurso' in trig:
        if 'formulario' in det and op.get('formSent') and not op.get('data'):
            say('preenchi os campos e mandei os dados por aqui'); ev('preencher_formulario'); return out
        if 'condicoes' in det and op.get('proposal'):
            say('li as condições. sim, autorizo a matrícula'); ev('autorizar_matricula'); out['intencao'] = 'aceitar_proposta'; return out
        if 'cobranca' in det and op.get('billed'):
            say('recebi, vou pagar', 'pronto, paguei!'); ev('realizar_pagamento'); return out
        if 'rgm' in det and op.get('rgmSent'):
            say('recebi o RGM, obrigada!'); ev('confirmar_recebimento_rgm'); out['intencao'] = 'encerrar_satisfeito'; return out
        if 'grade' in det: say('vi a grade, curti as matérias'); return out
        if 'vestibular' in det or 'redacao' in det: say('ok, vou fazer hoje à noite'); return out
    if op.get('academic') and re.search(r'academic|caa|canal do aluno|suporte do portal', txt):
        say('entendi, vou procurar o canal acadêmico. obrigado!'); ev('aceitar_canal_academico'); return out
    # V25.17: Zootecnia não é ofertada (site oficial); "só no semipresencial" deixou de ser resposta certa.
    if re.search(r'nao (temos|ofertamos|oferecemos|tem|existe|ha)|indisponiv|nao e ofertad|fora do catalogo', txt) and sc.get('type') == 'closed':
        say('entendi. então vou procurar zootecnia em outro lugar'); ev('desistir'); out['intencao'] = 'desistir'; return out
    if re.search(r'retorn|amanha|depois|horario', txt) and sc.get('type') in ('silent', 'defer'):
        say('pode ser, me chama depois então'); ev('combinar_retorno'); out['compromissos'].append('consultor vai retornar'); return out
    if 'pergunte de forma natural quanto vai custar' in hint:
        say('e quanto fica a mensalidade?'); out['perguntas_feitas'].append({'tema': 'preco', 'texto': 'quanto fica a mensalidade'}); return out
    if '?' in str(last.get('text', '')) and norm(sc.get('hidden')) not in said:
        say(str(sc.get('hidden') or 'prefiro estudar à noite')); return out
    if norm(sc.get('objection')) not in said:
        say(str(sc.get('objection') or 'e quanto custa?')); out['objecoes_pendentes'].append(clip(sc.get('objection'), 120)); return out
    say('entendi. qual seria o próximo passo?'); ev('duvida_principal_resolvida')
    return out

def mock_eval(body):
    msgs = [m.get('text', '') for m in body.get('transcript') or [] if consultant_authored(m)]
    allt = norm(' '.join(msgs)); first = msgs[0] if msgs else ''
    base = 5.0 + min(3.0, len(msgs) * 0.5) + (1.0 if '?' in ' '.join(msgs) else 0) - (2.0 if body.get('flags') else 0)
    crit = []
    for i, n in enumerate(CRITERIA):
        s = max(0.0, min(10.0, base + (0.5 if i % 2 else -0.5)))
        crit.append({'criterio': n, 'aplica': not (n == 'Follow-up e recuperação de leads' and 'retorn' not in allt), 'nota': round(s, 1), 'justificativa': 'Avaliação simulada localmente (sem IA real).',
                     'evidencia': ' '.join(first.split()[:12]) or 'Sem evidência na conversa', 'melhoria': 'Teste — configure a OpenAI para correção real.'})
    improve = [{'trecho': m, 'problema': 'Mensagem curta sem próximo passo (simulado).', 'criterio': 'Condução e fechamento de vendas', 'sugestao': m + ' Posso te enviar o formulário agora?'} for m in msgs if len(m) < 80][:2]
    return {'criterios': crit, 'pontos_positivos': ['Respondeu ao candidato.'] if msgs else [], 'pontos_negativos': ['Correção simulada.'],
            'resumo': 'Correção gerada pelo simulador local para testes.', 'conversao_possivel': 'inscri' in allt,
            'mensagens_a_melhorar': improve, 'mensagens_exemplares': [{'trecho': first, 'motivo': 'Abertura cordial (simulado).'}] if first else [],
            'erros_criticos': [{'tipo': 'promessa_sem_respaldo', 'trecho': m, 'explicacao': 'Prometeu valor fixo (simulado).'} for m in msgs if 'nunca muda' in norm(m)][:1]}
