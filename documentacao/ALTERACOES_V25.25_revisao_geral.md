# V25.25 · Correções da revisão geral (10/12/2026)

Estas correções vêm da revisão descrita em `REVISAO_GERAL_2026-12-10.md`. O resultado: 241 testes OK e uma sessão completa no servidor de teste (IA simulada) sem erros.

## Regressão da V25.24 (urgente)
- As 6 linhas das Engenharias 2.0 "para egressos" voltaram à lista de cursos do site. O catálogo usa a posição no array como id; sem essas linhas, 6 cursos ativos eram marcados como removidos. Os cursos para egressos continuam fora do catálogo pelo `REMOVED_OFFER_IDS`.
- A página agora procura a oferta pelo id (`seedOffer`), e não mais pela posição.

## IA (`ai_service.py`, prompts)
- **Eventos inferidos da fala do candidato:** frases negadas, perguntas e intenções futuras ("ainda não paguei", "vou pagar amanhã") não geram mais pagamento, prova ou formulário.
- **Autorização da matrícula pelo texto:** só conta com autorização explícita ("autorizo", "pode fazer a matrícula"). Não conta quando há negação, adiamento, condição ou pergunta. A autorização pedida pela própria IA continua igual.
- **IA avaliadora e cursos não ofertados:** ela recebe a lista de cursos não ofertados (Radiologia, Zootecnia, Medicina, Odontologia, Engenharias 2.0 para egressos…). Oferecer qualquer um deles conta como erro.
- **Perguntas sobre preço:** "primeira mensalidade" e objeções de preço ("caro", "desconto", "até quando") deixam de ser tratadas como pergunta repetida.
- **Horários:** "às 8" e "as 2 opções" não são mais lidos como horário já passado. "Às 8 horas" dito à tarde vira 20h.
- **Transcrição avaliada:** quebras de linha dentro de uma mensagem são neutralizadas, então o consultor não consegue forjar falas do candidato.
- **Entrada malformada:** recebe resposta 400 em vez de derrubar a conexão.
- **Site visto pelo candidato:**
  - as ofertas indisponíveis repetidas deixam de aparecer;
  - a graduação tem turma de fevereiro e a pós, turma de janeiro (1ª mensalidade em 25/01).

## Servidor e supervisor (`server.py`, `supervisor.html`, `trilha.py`)
- **AV3 com token obrigatório:** a AV3 só é aceita com o token da tentativa aberta pela central. Antes bastava omitir o `source`.
- **Data no futuro:** `completedAt` mais de 10 minutos à frente do servidor é recusado.
- **Envio cedo demais:** responde com o código próprio `cedo_demais`.
- **Painel da trilha:**
  - as notas e textos são escapados (fecha o XSS armazenado);
  - o progresso recebido é validado: notas de 0 a 100, `history` como lista e tamanhos limitados.
  - Toda a funcionalidade da trilha comercial foi mantida.
- **Rotas POST do supervisor:** exigem JSON da mesma origem (proteção contra CSRF).

## Página da AV3 (`03_simulacoes_completas.html`)
- **Salvar a ficha:** não desfaz mais uma mudança automática de fila. A fila só muda quando o consultor troca o campo "Fila".
- **SIAA:**
  - o débito e a matrícula anterior passaram do cenário 7 (Iara) para o 16 (Leo), como dizia a V25.20;
  - Pedagogia aparece como Semipresencial;
  - o RGM novo usa a série `SIM-RGM-27xxxx`, para não repetir o de matrícula antiga.
- **Modo offline:**
  - "não oferecemos", "não oferece" e "não é mais ofertado" encerram os casos de curso não ofertado;
  - "qualquer" não conta mais como pergunta "qual";
  - "vc" é reconhecido;
  - "não consta" e "vou conferir" não contam como consulta positiva no SIAA, e os casos 33 e 40 exigem que o SIAA tenha sido consultado.
- **Campanha:** uma proposta no valor base (sem bolsa) não exige campanha cadastrada; se houver uma, ela é apontada como errada.
- **IA fora do ar:**
  - se a IA estiver indisponível no início, a sessão abre offline com aviso;
  - com falha sem nova tentativa automática, o relógio para até o consultor tentar de novo;
  - o identificador da IA passa a ser o mesmo da tentativa da central.
- **Sessão retomada:** remove os cursos retirados e atualiza a disponibilidade.
- **Duas abas:** a aba desatualizada fica só para leitura. O histórico local guarda no máximo 15 tentativas.
- **Exportar .json:** com a devolutiva liberada só pelo supervisor, o botão some depois que o resultado chega à central.
- **Envio recusado por ser cedo demais:** a tela diz para tentar de novo em alguns minutos.
- **Jornada:** o lead que chega depois tem os prazos e a timeline contados a partir da chegada.
- **Correção offline:**
  - um simples "oi" não ganha mais pontos;
  - "sem alertas" só vale com atendimento real;
  - a nota de cada critério vai de 0 a 10, sem a base de 1 ponto.
- **Pós com parcelas:** o Portal mostra as parcelas, a 1ª vencendo em 25/01.
- **Tabela de pontualidade:** ficou coerente com a mensalidade escolhida.
- **Janela de 24h fechada:** bloqueia também o envio de materiais (formulário, cobrança, proposta, RGM…).
- **Mensagem:** limitada a 4.000 caracteres.
- **Painel "Informações corretas × erradas":** agora é idêntico à base. Inclui as Engenharias 2.0 para egressos, Medicina/Odontologia e os valores antigos de primeira mensalidade.

## Grades (base KB-V25-1.18 e página)
A grade da graduação agora tem o mesmo número de semestres da duração do curso:
- ADS: 4 semestres (antes tinha 5)
- Fisioterapia: 8 semestres (antes 10)
- Estética e Cosmética: 4 semestres (antes 6)
- Farmácia: a página passou a ter as mesmas 8 semestres da base (antes tinha 10)

As disciplinas foram redistribuídas na ordem original. As pós continuam em módulos.

Nas 9 grades de semipresencial que diziam "Práticas ... no polo" (Agronomia, Eng. de Produção, Eng. Civil, Nutrição, Biomedicina, Estética, Educação Física, Gestão Hospitalar e Serviço Social), a disciplina passou a dizer "no campus", como a base e a ficha. A página deixou de guardar grades de ofertas removidas (2, 6 e 28). Base KB-V25-1.19.

## Outros
- **Persona da Ana Assis:** sem o resto da Radiologia ("exames de imagem").
- **Testes novos:**
  - `test_v2525_av3_pagina.py`
  - `test_v2525_ia_correcoes.py`
  - `test_v2525_servidor_seguranca.py`
  - `test_v2524_bwipo_ativos.py`, que agora também confere que a lista do site não pula posições.
- **Testes antigos ajustados:** dois testes enviavam a AV3 sem token e agora abrem a tentativa pela central antes de enviar.

## Não feito
- **Trocar para o modo offline no meio de uma sessão com IA:** o motor offline depende de um estado que a IA não mantém. Por isso, com a IA fora do ar, o relógio para e o consultor tenta de novo.
- **Dados guardados no navegador:** quem souber abrir as ferramentas do navegador ainda consegue ler a correção salva localmente antes da liberação.
