# Avaliação 3 · V25.15 · Ajustes da revisão etapa por etapa (04/12/2026)

Foram ajustadas as listas A, B e C e os itens 23 e 24 da lista D. As Avaliações 01, 02 e 04 não mudaram.

**Como voltar ao estado anterior:**
- tag `V25.15-antes-ajustes-revisao` (commit 5250613);
- cópia em `backups\antes_ajustes_revisao_20261204_165645`.

## A · Punições indevidas e central

1. **Promessa sem respaldo.** A regra avalia cada frase (`promiseFlag`). Uma frase com ressalva, como "não posso garantir… existe reajuste anual", não é punida. "O valor nunca muda" e "não tem reajuste" continuam punidas.
2. **Oferta indisponível.** A checagem usa o curso citado na mensagem (`offerClaimFlag`), não só o curso inicial do cenário.
   - "Temos sim Biomedicina semipresencial" deixou de ser punido no caso de Enfermagem.
   - "Temos sim Enfermagem EAD" continua punido.
3. **Envio automático à central (só AV3, simulador de carteira).**
   - Ao iniciar uma prova, a central abre a tentativa em `/api/attempts/start` e devolve um identificador assinado (HMAC).
   - `/api/results` recusa com 403 um resultado da AV3 sem essa assinatura e também uma tentativa com menos de 3 minutos (`AV3_MIN_SECONDS`).
   - O token não é gravado.
   - A importação do supervisor, com senha, continua aceitando o JSON exportado.
   - AV01, AV02 e AV04 não mudaram.
   - O segredo vem de `RESULTS_SECRET` ou é gerado e guardado no banco.
   - **Limite:** a nota é calculada no navegador. Isso impede envios forjados por fora do simulador, mas não impede alterar a nota pelo DevTools.
   - **Atenção:** uma prova iniciada antes desta atualização não tem a assinatura. Nesse caso o resultado deve ir pelo JSON exportado.

## B · Regras e coerência do fluxo

4. **Preços do Bwipo.** Os cursos dos cenários usam os preços conferidos no Bwipo (somente leitura) em 04/12/2026. A base passou a KB-V25-1.13.
   - Graduação: ids 0, 1, 3, 4, 5, 7, 8, 11, 15, 17–26 e 36–40.
   - MBAs: ids 29 e 31, pelos produtos equivalentes do Bwipo.
   - Valor fictício identificado (sem produto ativo no Bwipo): ids 2, 6, 12, 13 e 28.
   - Os cadastros duplicados 16 (Pedagogia semi) e 27 (Administração EAD) saíram do exercício.
   - O modo offline do HTML usa a mesma tabela de 138 preços e a mesma lista de indisponíveis.
5. **Prazos.** Os prazos seguem o padrão real registrado na base.
   - O link da prova expira em 30 minutos; o texto de "48h para começar" foi removido.
   - O Pix vale cerca de 15 minutos; se expirar, o consultor gera outro.
   - O Portal informa que, no exercício, a compensação do boleto leva cerca de 3 horas simuladas.
6. **Vencimentos.** A 1ª mensalidade vence em 25/02 e as demais no dia 10, no Portal e na proposta. O "valor cheio" deixou de incluir o desconto do exercício.
7. **Polo e campus.** Em cursos semipresenciais com mais de um campus, o Site pede o campus dos encontros. A proposta mostra o polo da inscrição e esse campus.
8. **Produto da proposta.** A proposta usa o produto compatível com a inscrição, e não o último vinculado. O Portal orienta a vincular o produto.
9. **Pagamento no modo IA.** O sistema não paga mais sozinho no prazo. A IA candidata recebe um lembrete de cobrança pendente e decide pagar ou não, conforme o perfil e a conversa.
10. **Documento de identificação.**
    - Só foto ou documento de RG ou CNH vale como identificação; comprovante de pagamento não conta.
    - O documento de conclusão do ensino médio exige um histórico, certificado ou diploma enviado na conversa.
11. **Relógio.** O relógio avança em passos de até 5 minutos, para prova, resultado e pagamento acontecerem no horário devido e não no fim do salto.
12. **Follow-up.** Uma desistência registrada com o motivo conta como follow-up completo.
13. **Candidato que desistiu.**
    - Formulário, inscrição, prova, proposta, autorização, cobrança, pagamento, matrícula e RGM ficam bloqueados até o interesse ser retomado.
    - A IA não autoriza nem paga.
    - Provas pendentes são canceladas.

## C · Candidato offline mais realista

14. **Perguntas diretas.** O candidato responde perguntas sobre ensino médio, cidade, horário, início e dados, e não fica mais em silêncio. Sem resposta específica, ele pergunta qual é o próximo passo.
15. **Tempos.** Na carteira estática, o formulário leva 15 minutos, a autorização 10 minutos e o pagamento 10 minutos (Pix/cartão) ou 30 minutos (boleto). Antes de autorizar, o perfil "orçamento" pergunta se o valor tem reajuste e só autoriza depois de uma resposta sobre isso.
16. **Ingresso.**
    - A nota do vestibular varia (6 a 25 de 25).
    - A análise de ENEM ou diploma exige o documento na conversa. Quando o consultor pede, o candidato envia.
    - A análise pode ser indeferida, como a prova pode ter reprovação. Nesse caso o vestibular é oferecido.
17. **Escolaridade.** O formulário mostra a escolaridade (ensino médio concluído em AAAA).
18. **Textos neutros.** Os textos ao candidato ficaram neutros: "Aprovação confirmada", "Recebi! Agradeço pela ajuda.", entre outros.

## D · Itens 23 e 24

23. **Duração.** A nota interna "(a confirmar)" na duração (Zootecnia e MBAs) não aparece mais no site, no produto, na proposta nem para a IA.
24. **CPF.** O texto do CPF no Portal ficou: "Use o CPF que o candidato informou no formulário (Perfil › Ver dados do formulário), o mesmo usado no Site de inscrição."

## Verificação

- 125 testes automáticos passam, sendo 13 novos em `tests/test_v2515.py`.
- Três testes antigos foram atualizados por mudarem de propósito: o prazo de 48h, a versão da base e a marcação do RG.
- Navegador, com servidor de teste isolado:
  - sessão de prova offline com token emitido;
  - conversas de Ana e Eva;
  - fluxo de orçamento até o pagamento;
  - bloqueio de desistente;
  - escolha de campus;
  - envio à central aceito;
  - envio forjado recusado com 403;
  - nenhum erro no console.
