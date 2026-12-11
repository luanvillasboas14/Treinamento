# Revisão geral da Avaliação 03 (10/12/2026)

Esta revisão cobriu quatro etapas: início e pipeline, conversa, oferta e operações, e avaliação e supervisão. Cada achado foi conferido no código. Também rodamos uma sessão completa em servidor de teste, com IA simulada e dados fictícios: abertura → conversa → encerramento → avaliação → registro na central, sem erro no console.

## Já corrigido (V25.25, ainda não publicado)
- **Regressão da V25.24 (alta).** Ao apagar as 6 linhas das Engenharias 2.0 "para egressos" da lista do site, as posições do array saíram do lugar. Como o id é a posição, 6 cursos ativos passaram a ser marcados como removidos: Eng. de Computação, Eng. de Software, Eng. Elétrica, Eng. Mecatrônica, Estudos Teóricos Psicanalíticos e Filosofia EAD. No modo offline, eles apareciam como indisponíveis.
  - Correção: as linhas voltaram à lista; os 6 cursos para egressos continuam fora do catálogo pelo `REMOVED_OFFER_IDS`.
  - Novo teste garante que a lista não pula posições.
- **Persona da Ana Assis.** O objetivo ainda era "trabalhar com exames de imagem", resquício da Radiologia. Agora é a área da saúde.

## Alta prioridade
1. **Nota da AV3 forjável sem token** (`server.py:149`). O token só é exigido quando `source` vale `simulador-carteira`. Um POST sem `source` grava qualquer nota, e um `completedAt` no futuro faz esse registro aparecer sempre como a última tentativa.
2. **XSS no painel do supervisor, vindo da trilha** (`supervisor.html:94`, `trilha.py`). As notas da trilha entram no HTML sem escape, e a rota de progresso é pública. Esse código é da trilha comercial, feita por outro consultor.
3. **A IA infere pagamento ou prova a partir de frase negativa** (`ai_service.py`, `_infer_events`). Exemplo: "ainda não paguei" registra o pagamento.
4. **A IA infere a autorização da matrícula a partir de frases comuns** (`AUTH_RE`: "pode sim", "de acordo", "fechado"). Exemplo: "pode sim me chamar amanhã" autoriza a matrícula.

## Média
5. A IA avaliadora não recebe `cursos_nao_ofertados`: Engenharias 2.0 para egressos, Medicina, Odontologia etc. Oferecer esses cursos pode passar sem penalidade.
6. A IA trata como pergunta repetida qualquer menção a "primeira mensalidade" ou "caro/desconto" depois que o preço foi dito, e troca a mensagem por "não entendi".
7. A IA lê "às 8" (noite) ou "as 2 opções" como horário da manhã que já passou, e o compromisso some.
8. Salvar a ficha regrava o campo oculto de fila. Isso desfaz movimentos automáticos e conta como fila incorreta.
9. O débito e a matrícula anterior do SIAA estão no cenário 7 (Iara, pós de Gestão Escolar). O certo seria o cenário 16 (Leo, Gestão Comercial).
10. Offline: "não consta" e "vou conferir" contam como consulta positiva no SIAA; "não oferecemos" não encerra os casos de curso não ofertado; "qualquer" casa com `qual`; "vc" não é reconhecido.
11. A checagem da campanha no SIAA falha quando o preço enviado é o valor base, sem bolsa.
12. A grade de Farmácia tem 10 semestres, mas a ficha diz 8. ADS, Fisioterapia e Estética têm grade com mais períodos do que a duração.
13. Com a IA fora do ar (sem créditos ou 413), o atendimento trava e o relógio continua contando. Se a IA não estiver disponível no início, a sessão abre offline sem aviso.
14. Sessões salvas antes da V25.23/24 continuam com Radiologia e as Engenharias 2.0 disponíveis ao serem retomadas.
15. Duas abas abertas sobrescrevem a sessão uma da outra, e o histórico local de tentativas cresce sem limite.
16. O consultor pode forjar falas na transcrição usando quebras de linha. A devolutiva "liberada pelo supervisor" vaza pelo "Exportar .json". As rotas POST do supervisor não têm proteção contra CSRF.

## Baixa
- Na Jornada, leads que chegam depois mantêm os prazos da hora 0.
- O RGM novo da Iara coincide com o RGM antigo (`SIM-RGM-0007`).
- Pós com parcelas não mostra o vencimento.
- Materiais (formulário, cobrança) saem com a janela de 24h fechada.
- Entradas malformadas derrubam a conexão sem resposta 400. O campo de mensagem não tem limite de tamanho.
- A correção offline dá cerca de 4/10 por critério para um simples "oi".
- O SIAA mostra "Pedagogia (EAD)", mas Pedagogia é só semipresencial.
- O 403 de "cedo demais" aparece como "envio indisponível".

## Conferido sem problema
- Os preços do HTML batem com a base nos 132 cursos.
- Os descontos e o `CAMPUS_INFO` estão corretos.
- O CPF fictício sai sempre inválido, de propósito.
- A ordem do Portal/RGM está correta.
- "Primeira mensalidade" é usado de forma consistente.
- As notas ficam entre 0 e 10.
- Não há SQL injection.
- O CSV é protegido contra fórmulas.
- O tratamento de envio duplicado funciona.
- Os 42 cenários e as carteiras estão corretos.
