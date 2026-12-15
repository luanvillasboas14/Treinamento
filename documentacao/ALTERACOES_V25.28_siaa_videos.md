# V25.28 — SIAA mais próximo do sistema real

Base: dois vídeos do SIAA real gravados em 15/12/2026 (`consulta-cpf.mp4` e `campanhas-vestibular.mp4`). Do vídeo foi copiado apenas o layout. Os nomes, os CPFs, as inscrições e os logins da simulação são fictícios.

## Menu e abas

- O painel 🏛 SIAA ganhou o menu em árvore do sistema: Acadêmico, Administrativo, Central Atendimento Ao Aluno, Financeiro › Consulta Alunos - CAF, Vestibular › Consultas › Consulta De Candidatos Por Cpf e Vestibular › Campanha/Descontos › Cadastro De Candidatos Em Campanhas Vestib.
- As telas abertas aparecem como abas (Início + telas abertas).
- A entrada continua pedindo o CPF fictício da ficha.

## Consulta de Candidatos por CPF

- Barra com Vestibular (select), CPF, Nome (preenchido automaticamente), Pesquisar e Limpar.
- A lista mostra só as inscrições do vestibular selecionado. As inscrições anteriores aparecem ao trocar o vestibular, com a etapa "VEST. ANTERIOR".
- As colunas seguem a tela real: Seq. Vest, Etapa, Dt. Prova, Inscricao, Inscricao Crm., Empresa, Curso Aprovado, Curso Solicitado, Metodologia (Novo EAD / Semipresencial), Situacao, Dt. Pagto., Dt. Aceite, Dt. Aceite Termo, Matric. Isenta, Ins. Isenta, Nota Redacao, Pontos Merito, Nota Multipla Escolha, Nota Enem, Nota Enceja, Polo, Cupom, Outros Descontos, Campanha, Atendimento e Nome Consultor.
- No fim foi mantida a coluna RGM, que o caso "matrícula já efetivada" precisa.
- A Situação usa os valores curtos do sistema (Indefinido, Aprovado, Reprovado, Matriculado). A situação detalhada aparece na observação, abaixo da tabela.
- O curso aparece como "código - NOME (GRAU)", com código fictício. O polo aparece como "50 - São Paulo - Barra Funda - SP".

## Cadastro de Candidatos em Campanhas

- Ao abrir a tela aparece o modal **Seleção do Polo** com o botão "Acessar", que mostra os polos no formato "50 - POLO SP_BARRA FUNDA". O polo é o de atuação do consultor. "Trocar polo" reabre o modal.
- O formulário tem Mostrar Campanhas (Ativas), Tipo de Ensino, Campanha "(id) nome", Vestibular "626 - GRADUAÇÃO EAD (CSED) - 2027/1", Inscrição/Nome com sugestão "(inscrição) NOME", Observação, 💾 Salvar e Limpar.
- **COTA UTILIZADA x / y** por polo e campanha. A 2924 (20%) e as estratégicas estão esgotadas e abrem o modal **Cota do Polo — COTA ESGOTADA!**.
- A tabela de candidatos tem as colunas Inscrição, Situação, Candidato, Data Cadastro, Ativo, Pago e Observação. A lista de outros candidatos é fictícia.
- Mensagens do sistema:
  - Salvar novamente na mesma campanha: "Candidato já cadastrado nessa campanha. Altere o status do candidato no campo Ativo na tabela abaixo."
  - Salvar em outra campanha estando ativo: modal **Substituição** ("… Deseja substituir?!" SIM/NÃO). No SIM, a campanha anterior fica com Ativo = Não e a observação "Desativação realizada via substituição de campanha em WFINMAN43 <login>"; aparecem "Desativado com Sucesso !" e "Adicionado com Sucesso !".
  - Mudar o campo Ativo na tabela: "Atualizado com sucesso !". Reativar outra campanha desativa a anterior.
- A correção continua usando a campanha **ativa** do candidato. Se o consultor desativar a campanha, a cota fica sem cadastro.

## Testes

- `tests/test_v2520_siaa.py`: o teste da entrada antes proibia qualquer "Seleção do Polo". Agora ele exige que o CPF venha primeiro e permite a seleção do polo apenas no cadastro em campanhas, como no SIAA.
- Novo: `tests/test_v2528_siaa_real.py`.
- Resultado: 248 testes OK. Também foi feita uma sessão mock no navegador, sem erros no console, cobrindo CPF, polo, cota esgotada, cadastro, duplicidade, substituição e reativação.

## O que não aparece nos vídeos (suposições)

- Colunas depois de "Nome Consultor".
- Rótulo real da Etapa para vestibular comum e segunda graduação.
- Campanhas e vestibular da pós (são fictícios).
- Quantidade real de cota por polo.
