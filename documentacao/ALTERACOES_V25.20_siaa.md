# V25.20 · SIAA no simulador (Avaliação 03)

Adiciona o SIAA (Sistema Acadêmico) simulado, para o consultor:
- conferir débitos;
- verificar ações que antes exigiam acionar o suporte;
- cadastrar a campanha de bolsa antes das condições finais.

Todos os dados são fictícios (LGPD): CPF gerado pelo simulador e RGM `SIM-RGM-xxxx`. Os dados reais das capturas de tela não foram usados.

Backup dos arquivos originais: `backups/antes_siaa_<data>`.

## Nova aba 🏛 SIAA (entre Portal e Tarefas)

**Identificação do candidato**
- Ao abrir a aba, o SIAA pede o CPF do candidato (o CPF fictício da ficha do negócio).
- O CPF fica no topo do painel e pode ser trocado no botão "Trocar".

**Consulta de Candidatos por CPF**
- Colunas: Etapa (vestibular), Inscrição, Empresa, Curso, Situação, Dt Aceite, Polo, RGM e Observação.
- Mostra inscrições anteriores (ex-aluno, trancado, matriculado) e a inscrição atual.
- A situação vem do andamento real do caso: Inscrito, Aguardando prova, Aprovado, Reprovado, Resultado indisponível por pendência financeira, Matriculado e outras.

**Consulta Alunos - CAF**
- Escolha a empresa: 12 G-EAD, 7 Pós EAD, 24, 78 ou 79.
- Busque por CPF, nome completo ou RGM.
- Abas Vencidos, A Vencer e Pagos.
- Cada título mostra parcela, vencimento, valor, multa/juros, dias de atraso e **portador do débito**.

**Cadastro de Candidatos em Campanhas**
- Campos: campanha, vestibular, inscrição ou nome, observação. Mostra a "COTA UTILIZADA".
- Campanhas de graduação: as reais 2924, 2926, 2928 e 2929.
- Campanhas da pós: 3101, 3102 e 3103, **fictícias** (marcadas assim na tela).

## Suporte substituído pelo SIAA

Os botões "Acionar suporte" e "Consultar suporte" saíram das ações rápidas. Agora não existe mais bloqueio institucional nesses casos.

| Caso | Antes | Agora |
|---|---|---|
| 17 Maya e 23 Isa (inscrição "deu erro") | Bloqueio + suporte | A inscrição consta no SIAA ("o candidato não viu a confirmação"). O consultor confere o CPF, confirma ao candidato e segue para o vestibular. Fila esperada: Inscrição. |
| 40 Laís (sobrenome novo) | Bloqueio + suporte | O SIAA mostra "Cadastro atualizado: sobrenome alterado". Fila esperada: Inscrição. |
| 33 Olívia (curso do Aceite) | Bloqueio + suporte | O SIAA mostra o Aceite em Gestão Escolar (pós) com RGM. Fila esperada: Aceite. |
| 42 Rafael (RGM não chegou) | Bloqueio + suporte | A matrícula já foi efetivada. Ao consultar o CPF no SIAA o RGM aparece e pode ser enviado. "Gerar RGM" orienta a consultar o SIAA. |

Pedir ao candidato para **refazer** uma inscrição que já constava no SIAA gera a flag "Pediu para refazer uma inscrição que já constava no SIAA" e reduz a nota de execução.

## Débitos (caso 18, Rui)

1. Rui é ex-aluno de Gestão Comercial, trancado em 2025, com duas mensalidades em aberto. O portador é **Recupera Cobranças** (assessoria fictícia).
2. Ao "Consultar resultado", aparece um erro de pendência financeira que manda consultar o CAF.
3. O consultor deve informar o débito **e dizer quem é o portador**. Sem o portador, o candidato pergunta "pra quem eu pago?".
4. Depois disso, o candidato regulariza (baixa simulada no CAF) e pergunta pelo resultado.
5. A nova consulta mostra aprovado.

Leo (7) e Guto (39), alunos ativos, também têm uma mensalidade vencida no CAF, para dar realismo. Isso não muda a avaliação deles. Os demais candidatos aparecem sem débito.

## Campanha de bolsa antes das condições finais

A campanha deve corresponder à cota escolhida no Produto. Exemplo: "Balcão | Comercial 10%PS/5%DS" corresponde à 2928.

Se as condições finais forem enviadas sem a campanha certa:
1. Entra uma flag:
   - "Condições finais enviadas sem cadastrar a campanha de bolsa no SIAA", ou
   - "Campanha de bolsa cadastrada no SIAA diferente da condição enviada".
2. O candidato reclama ("a bolsa não aparece no meu cadastro") e não autoriza.
3. Quando o consultor corrige no SIAA, o candidato autoriza.

Isso **não bloqueia** o fluxo, mas pesa na nota. Nos casos que já começam com proposta enviada (Nara, Vitor e Rafael), a campanha já vem cadastrada.

## Avaliação

| Caso | Execução operacional |
|---|---|
| Inscrição/cadastro (17, 23, 33, 40) | Consulta por CPF no SIAA 5 + confirmação ao candidato 3 + próximo passo 2, menos 3 se pediu para refazer |
| Débito (18) | CAF consultado 3 + débito informado 2 + portador informado 3 + resultado/próximo passo 2 |
| RGM não recebido (42) | SIAA consultado 4 + RGM enviado 6 |
| Matrícula completa (rgm) | Inclui a etapa "campanha correta no momento da proposta" (9 etapas) |

O avaliador com IA (`prompts/avaliador.md`) ganhou a seção "V25.20 · SIAA".

## Arquivos alterados

- `03_simulacoes_completas.html`: aba, dados, fluxos, avaliação e CSS do SIAA.
- `ai_service.py`: o candidato com IA passa a saber do débito, do portador, da regularização e da bolsa ausente ou divergente.
- `prompts/avaliador.md`: regras do SIAA.
- `conhecimento/perfis_candidatos.json`: personas 17, 18, 23, 33, 40 e 42 sem "acionar suporte" nos desfechos.
- `tests/test_v2512.py` e `tests/test_v2513.py`: lista de abas e filtro de ações atualizados.
- `tests/test_v2520_siaa.py`: novo arquivo, 18 testes.

Resultado: 178 testes OK.

## V25.21 · RGM só pelo Portal

- O painel "⚡ Ações operacionais" (abaixo da conversa) foi removido; a única ação que restava nele era "Enviar RGM".
- O RGM agora é enviado somente pelo 🎓 Portal de Matrícula (etapa 4, botão "📤 Enviar RGM ao candidato"). O modelo /rgm da conversa passa a indicar o Portal.
- Testes ajustados (test_v2513 e test_v2520_siaa): 178 OK.

