# V25 — Decisões tomadas e pontos em aberto

## Pendente de material
- **Atendimentos reais (ganhos e perdidos) não foram fornecidos.** A seção 3 do pedido (análise das conversas e biblioteca real) não pôde ser feita. A estrutura está pronta: `conhecimento/exemplos_conversas.json` tem 8 exemplos **fictícios**, marcados com `"origem": "ficticio_aguardando_conversas_reais"`. Quando os arquivos chegarem: anonimizar (nomes, telefones, e-mails, CPF, RG, endereços, RGM, protocolos), substituir os exemplos e produzir `ANALISE_CONVERSAS_REAIS.md`. O servidor usa a biblioteca automaticamente (estilo para o candidato, boas/más práticas para o avaliador).

## Dependem da operação
| Ponto | Situação na V25 | O que confirmar |
|---|---|---|
| Taxa de inscrição | Fictícia: R$ 49,90 (graduação) e R$ 79,90 (pós) | Valores oficiais e se há isenção |
| Formas de pagamento | Fictício: boleto, Pix ou cartão | Formas oficiais por nível |
| Modalidade por curso | Licenciaturas e saúde em semipresencial (inclusive Pedagogia id 0 e Gestão Hospitalar, V25.1) (Decreto 12.456/2025); Enfermagem, Psicologia e Direito como não ofertados | Portfólio oficial da operação; grau de Educação Física; enquadramento de Gestão Hospitalar e Serviço Social |
| Pedagogia (id 0) | **Resolvido na V25.1**: passou a semipresencial; cenários mantidos | — |
| Durações de pós/MBA novas | 6 ou 9 meses, marcadas "a confirmar" | Duração oficial de cada curso |
| Polos e endereços | 14 polos, endereços fictícios | Lista oficial e turnos |
| Prazos reais | Prova 40 min, resultado 60, redação 45 + 90, ENEM 120, documental 180, suporte 60 (simulados) | Prazos reais para calibrar `regras_simulacao` |
| Taxa de reprovação | 15% (sorteio controlado) + cenário 4 | Percentual desejado no treinamento |

## Decisões técnicas (justificadas)
- **Card não se move mais sozinho** quando o aluno responde. Motivo: o movimento automático contava como acerto do consultor, e o pedido é avaliar a movimentação feita por ele. Se o Bwipo real move automaticamente, dá para reativar e excluir esses movimentos da pontuação.
- **Fórmula de filas:** 50% fila final + 50% tempo na fila correta (desde a primeira ação do consultor; carência de 10 min simulados após cada mudança da fila esperada; fila parcial = metade). Leads não tocados continuam com nota zero; o tempo antes do primeiro contato não conta, para não punir a ordem de atendimento duas vezes (isso já está em Gestão da carteira).
- **/redacao preservado** como modelo de mensagem (era um dos 39); o recurso novo é **/enviar-redacao**.
- **Prompts de follow-up genérico** são julgados pela própria IA do candidato com regra explícita; o prazo de perda é decidido pelo sistema (relógio).
- **Devolutiva imediata por padrão** (`FEEDBACK_CONSULTOR=imediata`); mude para `liberada` no `.env` se preferir liberar caso a caso.
- **Offline** ganhou a mesma espera de resultados e atrasos de resposta; por isso a versão offline mudou para AV3-carteira-3.0.
