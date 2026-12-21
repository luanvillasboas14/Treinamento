"""Pesquisa na internet a matriz (disciplinas) dos principais cursos EAD da Cruzeiro e das concorrentes, confere cada resultado
na página de origem e já gera a comparação com a grade da Cruzeiro. Grava central/grades_pesquisadas.json e embute o mesmo
conteúdo no central/index.html (entre os marcadores /*GRADES_PESQ*/ e /*FIM_GRADES_PESQ*/).

Uso (na pasta do projeto):  python -I scripts/pesquisar_grades.py [--fase busca|comparar|embutir|tudo] [--mock]
Precisa de OPENAI_API_KEY (lida do .env se não estiver no ambiente). Custa chamadas de pesquisa web da OpenAI (~100 buscas).
Respeita robots.txt ao conferir a página de origem e acessa só o endereço que a IA citou (1 pedido por página).
"""
import argparse, html, json, os, re, sys, threading, time, unicodedata, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
SAIDA = RAIZ / 'central' / 'grades_pesquisadas.json'
INDEX = RAIZ / 'central' / 'index.html'
DATA = time.strftime('%Y-%m-%d')

# nome no catálogo da Cruzeiro (chave) -> como pesquisar
CURSOS = ['Administração', 'Análise E Desenvolvimento De Sistemas', 'Ciências Contábeis', 'Gestão De Recursos Humanos', 'Gestão Comercial',
          'Gestão Financeira', 'Logística', 'Marketing', 'Processos Gerenciais', 'Gestão Da Tecnologia Da Informação']
FACULDADES = {  # id -> (nome para pesquisar, domínios oficiais)
    'cruzeiro': ('Cruzeiro do Sul Virtual', ('cruzeirodosulvirtual.com.br', 'cruzeirodosul.edu.br', 'cruzeirosul.com.br', 'eduit.com.br')),
    'estacio': ('Estácio', ('estacio.br',)), 'uninter': ('Uninter', ('uninter.com',)), 'anhanguera': ('Anhanguera', ('anhanguera.com',)),
    'unicesumar': ('UniCesumar', ('unicesumar.edu.br',)), 'unip': ('UNIP', ('unip.br',)), 'uninove': ('Uninove', ('uninove.br',)),
    'uniasselvi': ('UNIASSELVI', ('uniasselvi.com.br',)), 'fmu': ('FMU', ('fmu.br',)), 'saojudas': ('São Judas', ('usjt.br', 'saojudas.br')),
}
_trava = threading.Lock()


def carregar_env():
    f = RAIZ / '.env'
    if not f.exists():
        return
    for linha in f.read_text(encoding='utf-8', errors='replace').splitlines():
        m = re.match(r'\s*(OPENAI_API_KEY|OPENAI_MODEL)\s*=\s*(.+)$', linha)
        if m and not os.environ.get(m.group(1)):
            os.environ[m.group(1)] = m.group(2).strip().strip('"').strip("'")


def norm(s):
    return re.sub(r'\s+', ' ', ''.join(c for c in unicodedata.normalize('NFD', str(s).lower()) if unicodedata.category(c) != 'Mn')).strip()


def meses(txt):
    t = norm(txt or '')
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*(anos?|semestres?|meses)', t)
    if not m:
        return None
    n = float(m.group(1).replace(',', '.'))
    return int(round(n * (12 if m.group(2).startswith('ano') else 6 if m.group(2).startswith('sem') else 1)))


def texto_da_pagina(corpo):
    s = corpo.decode('utf-8', 'replace')
    s = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', s)
    return norm(html.unescape(re.sub(r'<[^>]+>', ' ', s)))


def conferir(disc, fontes):
    """Abre a página citada (respeitando robots.txt) e mede quantas disciplinas aparecem nela. Devolve (cobertura|None, fonte_usada, oficial_dominio)."""
    import central_monitor
    for url in fontes:
        if not url.startswith('https://'):
            continue
        try:
            if not central_monitor._robots_permite(url, central_monitor._abrir):
                continue
            corpo = central_monitor._abrir(url)
        except Exception:
            continue
        if corpo[:4] == b'%PDF':
            continue
        pg = texto_da_pagina(corpo)
        if len(pg) < 500:
            continue
        achou = sum(1 for d in disc if norm(d) in pg)
        return round(achou / len(disc), 2), url
    return None, (fontes[0] if fontes else '')


def oficial(url, dominios):
    host = (urllib.parse.urlsplit(url).hostname or '').lower()
    return any(host == d or host.endswith('.' + d) for d in dominios)


def buscar_um(cfg, central, fid, curso, dica=0):
    nome, dominios = FACULDADES[fid]
    textos = {1: 'Dica: procure primeiro no site oficial (domínio %s) a página do curso e sua grade curricular / lista de disciplinas.' % dominios[0],
              2: 'Dica: procure a "estrutura curricular" ou "o que você vai aprender" / "disciplinas" do curso, nos sites ' + ', '.join(dominios) + ' (também aceito: cruzeirosul.com.br e ead.eduit.com.br).'}
    dica = textos.get(dica, '') if isinstance(dica, int) else dica
    for tentativa in range(3):
        try:
            r = central._buscar_grade_web(cfg, nome, curso, dica)
            break
        except RuntimeError as e:
            time.sleep(3 * (tentativa + 1))
            r = {'encontrado': False, 'disciplinas': [], 'fontes': [], 'erro': str(e)}
    item = {'id': fid, 'curso': curso, 'encontrado': bool(r.get('encontrado')), 'disciplinas': r.get('disciplinas', []), 'duracao': r.get('duracao', ''),
            'fontes': r.get('fontes', []), 'erro': r.get('erro', '')}
    if cfg.provider == 'mock':
        item.update(cobertura=None, fonte=(item['fontes'] or [''])[0], oficial=False, aceito=item['encontrado'], motivo='mock')
        return item
    if not item['encontrado'] or len(item['disciplinas']) < 6 or not item['fontes']:
        item.update(cobertura=None, fonte='', oficial=False, aceito=False, motivo='poucas disciplinas ou sem fonte' if item['encontrado'] else 'não encontrado')
        return item
    cob, fonte = conferir(item['disciplinas'], item['fontes'])
    item.update(cobertura=cob, fonte=fonte, oficial=oficial(fonte, dominios))
    if cob is not None and cob < 0.3:
        item.update(aceito=False, motivo='só %d%% das disciplinas aparecem na página citada' % int(cob * 100))
    else:
        item.update(aceito=True, motivo='conferida na página' if cob is not None and cob >= 0.5 else 'não foi possível conferir na página (pode ser PDF ou carregada por script)')
    return item


def fase_busca(cfg, central, so, tarefas=None, dica=0):
    tarefas = tarefas or [(fid, c) for c in CURSOS for fid in FACULDADES]
    if so:
        tarefas = tarefas[:so]
    itens, feitas = [], [0]

    def run(t):
        it = buscar_um(cfg, central, *t, dica=dica)
        with _trava:
            feitas[0] += 1
            print('[%d/%d] %-10s %-38s %s' % (feitas[0], len(tarefas), t[0], t[1][:38], 'OK ' + str(len(it['disciplinas'])) if it['aceito'] else 'x ' + it['motivo']), flush=True)
        return it
    with ThreadPoolExecutor(max_workers=4) as ex:
        itens = list(ex.map(run, tarefas))
    return itens


def cursos_todos():
    """Cursos de graduação EAD do catálogo (sem versões 2.0/4.0, formação pedagógica, engenharias EAD e duplicatas)."""
    sp = re.compile(r'\b2\.0\b|\b4\.0\b|\blicenciados\b|forma[cç][aã]o pedag[oó]gica|form\. ped\.|\(p/ bach|\bR2\b', re.I)
    fora = {norm('Interdisciplinar Em Humanidades (1)'), norm('Interdisciplinar Em Humanidades (2)'), norm('Influenciador EAD')}
    out = []
    for x in carregar_catalogo().values():
        c = re.sub(r'\s*\((bacharelado|licenciatura)\)', '', x['curso']).strip()
        if sp.search(x['curso']) or re.match(r'(?i)^engenharia', x['curso']) or norm(c) in fora or norm(c) in {norm(k) for k in out}:
            continue
        out.append(c)
    return out


def carregar_catalogo():
    t = INDEX.read_text(encoding='utf-8')
    i = t.index('window.FACULDADES_DATA'); j = t.index('</script>', i); s = t[i:j]
    d = json.loads(s[s.index('=') + 1:].strip().rstrip(';'))
    return {norm(x['curso']): x for x in d['cruzeiro_cursos_tabela']['itens']}


def fase_comparar(cfg, central, dados):
    cat = carregar_catalogo()
    ok = {(i['id'], i['curso']): i for i in dados['itens'] if i['aceito']}
    comps, feitas = dict(dados.get('comparacoes') or {}), [0]
    pares = [(fid, c) for (fid, c) in ok if fid != 'cruzeiro' and ('cruzeiro', c) in ok and '%s|%s' % (fid, c) not in comps]

    def run(par):
        fid, curso = par
        cz, cc = ok[('cruzeiro', curso)], ok[par]
        cat_c = cat.get(norm(curso), {})
        linhas = ['Curso: ' + curso + ' (EAD)', 'Concorrente: ' + FACULDADES[fid][0],
                  'CRUZEIRO · descrição: ' + (cat_c.get('descricao_csv') or 'não informada'),
                  'CRUZEIRO · duração: ' + (cz.get('duracao') or (str(cat_c.get('semestres')) + ' semestres' if cat_c.get('semestres') else 'não informada')),
                  'CRUZEIRO · temas listados: ' + '; '.join(cz['disciplinas']),
                  'CRUZEIRO · arquivo de grade cadastrado (conteúdo NÃO lido): ' + (cat_c.get('bwipo', {}).get('gradeFile') or 'nenhum'),
                  'CONCORRENTE · duração/carga: ' + (cc.get('duracao') or 'não informada'),
                  'CONCORRENTE · temas listados: ' + '; '.join(cc['disciplinas']),
                  'CONCORRENTE · fonte: ' + cc['fonte']]
        user = 'CONTEXTO\n' + '\n'.join(linhas) + '\n\n<grade_concorrente>\n\n</grade_concorrente>'
        for tentativa in range(3):
            saida, erro = central._ia_chamar(cfg, 'comparacao_grades', central.SCHEMA_GRADES, central.PROMPT_GRADES, user, 1400)
            if not erro:
                break
            time.sleep(3 * (tentativa + 1))
        with _trava:
            feitas[0] += 1
            print('[comparação %d/%d] %s %s %s' % (feitas[0], len(pares), fid, curso[:30], 'ok' if not erro else 'FALHOU'), flush=True)
        if erro:
            return par, None
        f = lambda k: central._txt(saida.get(k), 1500)
        return par, {'resumo': f('resumo'), 'em_comum': central._lista(saida.get('em_comum'), 12, 160), 'diferenciais_cruzeiro': central._lista(saida.get('diferenciais_cruzeiro'), 10, 200),
                     'pontos_a_verificar': central._lista(saida.get('pontos_a_verificar'), 10, 200), 'argumento_de_venda': f('argumento_de_venda'),
                     'pergunta_ao_aluno': f('pergunta_ao_aluno'), 'limitacoes': f('limitacoes')}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for par, c in ex.map(run, pares):
            if c:
                comps['%s|%s' % par] = c
    return comps


def limpar(dados, central):
    """Reaplica os filtros atuais (linhas de introdução, caixa alta, utm) em resultados de rodadas anteriores."""
    import re as _re
    for i in dados['itens']:
        disc = [central._nome_disciplina(l.strip().strip('*').strip()) for l in i['disciplinas']]
        disc = [l for l in disc if l and not _re.match(r'(?i)(fonte|dura[çc][ãa]o|carga|com base|segundo|a matriz|abaixo|veja|observa|nota:|[ºo°]\s*(semestre|per[ií]odo)|(semestre|per[ií]odo|m[óo]dulo)\s*\d)', l) and not l.endswith(':') and len(l) <= 90]
        i['disciplinas'] = list(dict.fromkeys(disc))
        i['fonte'] = central._limpa_url(i['fonte']) if i.get('fonte') else ''
        i['fontes'] = [central._limpa_url(u) for u in i.get('fontes', [])]
        if i['aceito'] and len(i['disciplinas']) < 6:
            i['aceito'], i['motivo'] = False, 'poucas disciplinas após limpeza'
    return dados


def embutir(dados):
    enxuto = {'coletado_em': dados['coletado_em'], 'aviso': dados['aviso'],
              'itens': [{k: i[k] for k in ('id', 'curso', 'disciplinas', 'duracao', 'meses', 'fonte', 'oficial', 'cobertura')} for i in dados['itens'] if i['aceito']],
              'comparacoes': dados['comparacoes']}
    js = json.dumps(enxuto, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    with open(INDEX, encoding='utf-8', newline='') as fh:
        t = fh.read()
    a, b = t.index('/*GRADES_PESQ*/'), t.index('/*FIM_GRADES_PESQ*/')
    t = t[:a] + '/*GRADES_PESQ*/' + js + t[b:]
    with open(INDEX, 'w', encoding='utf-8', newline='') as fh:
        fh.write(t)
    print('Embutido no index.html: %d grades, %d comparações, %d KB' % (len(enxuto['itens']), len(enxuto['comparacoes']), len(js) // 1024))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fase', default='tudo', choices=['busca', 'busca2', 'comparar', 'embutir', 'tudo'])
    ap.add_argument('--mock', action='store_true')
    ap.add_argument('--so', type=int, default=0, help='limita o número de buscas (teste)')
    ap.add_argument('--todos', action='store_true', help='pesquisa todos os cursos do catálogo que ainda não foram pesquisados (acrescenta ao arquivo existente)')
    a = ap.parse_args()
    carregar_env()
    if a.mock:
        os.environ['AI_PROVIDER'] = 'mock'
    import central, ai_service
    cfg = ai_service.Config()
    if cfg.provider not in ('openai', 'mock'):
        sys.exit('IA desligada: defina OPENAI_API_KEY.')
    existe = SAIDA.exists() and not a.mock
    dados = json.loads(SAIDA.read_text(encoding='utf-8')) if existe and (a.todos or a.fase not in ('busca', 'tudo')) else {}
    if a.fase in ('busca', 'tudo'):
        if a.todos and dados:
            feitos = {(i['id'], i['curso']) for i in dados['itens']}
            for i in dados['itens']:
                if not i['aceito']:
                    i['dica_usada'] = True      # já tentadas com a dica do site oficial (rodada anterior)
            tarefas = [(fid, c) for c in cursos_todos() for fid in FACULDADES if (fid, c) not in feitos]
            novos = fase_busca(cfg, central, a.so, tarefas)
            for i in novos:
                i['meses'] = meses(i['duracao'])
            dados['itens'] += novos
        else:
            itens = fase_busca(cfg, central, a.so)
            for i in itens:
                i['meses'] = meses(i['duracao'])
            dados = {'coletado_em': DATA, 'aviso': 'Pesquisado na internet por IA e conferido na página de origem quando possível. Confirme na página da faculdade antes de usar com o aluno.',
                     'itens': itens, 'comparacoes': {}}
        dados['coletado_em'] = DATA
        SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding='utf-8')
    if a.fase == 'busca2':
        def retentar(nivel, filtro):
            falhas = [(i['id'], i['curso']) for i in dados['itens'] if not i['aceito'] and not i.get('dica_usada') and filtro(i)]
            novos = {(i['id'], i['curso']): i for i in fase_busca(cfg, central, a.so, falhas, dica=nivel)}
            for k, i in enumerate(dados['itens']):
                if (i['id'], i['curso']) in falhas:
                    n = novos.get((i['id'], i['curso']))
                    if n and n['aceito']:
                        n['meses'] = meses(n['duracao'])
                        dados['itens'][k] = n
                    elif nivel == 2 or i['id'] != 'cruzeiro':
                        i['dica_usada'] = True
            SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding='utf-8')
        retentar(1, lambda i: True)
        retentar(2, lambda i: i['id'] == 'cruzeiro')
    if a.fase in ('comparar', 'embutir', 'tudo'):
        limpar(dados, central)
        SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding='utf-8')
    if a.fase in ('comparar', 'tudo'):
        dados['comparacoes'] = fase_comparar(cfg, central, dados)
        SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding='utf-8')
    if a.fase in ('embutir', 'tudo'):
        embutir(dados)
    aceitos = [i for i in dados['itens'] if i['aceito']]
    print('Resumo: %d de %d buscas aceitas; %d comparações' % (len(aceitos), len(dados['itens']), len(dados['comparacoes'])))


if __name__ == '__main__':
    main()
