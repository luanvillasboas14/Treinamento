# V25.16 — Correção da IA e realismo do candidato (Avaliação 03)

Pedido: "Inclua o 4, 5, 7. Quanto ao realismo, 1, 2, 3, 4, 5, 8, 9, 11, 12".

- Escopo: somente a Avaliação 03 (simulador de carteira).
- AV01, AV02 e AV04 não foram alteradas.
- `/api/results` e `results.js` não mudaram.
- O motor híbrido continua: IA e offline.
- Ponto de restauração:
  - tag `V25.15`;
  - backup `backups/antes_ia_realismo_20261204_184825`, com html, server, ai_service, prompts, conhecimento e supervisor.

## Correção da IA

### 4. Critério "não se aplica"

O avaliador agora marca `aplica: false` quando o caso não deu oportunidade real para um critério. Exemplos:
- não houve objeção;
- não houve retorno a combinar;
- caso só acadêmico.

Regras:
- A nota desse critério continua visível, mas **sai da média** da qualidade comercial.
- Quatro critérios sempre se aplicam: Comunicação, Clareza, Humanização e Atenção aos detalhes. O servidor força isso.
- O avaliador não pode usar "não se aplica" para fugir de nota baixa quando havia oportunidade.

### 5. Erros críticos limitam a nota

O avaliador lista erros graves do consultor:
- informação incorreta;
- promessa sem respaldo;
- preço ou condição inventada;
- oferta indisponível apresentada como disponível;
- pressão ou desrespeito;
- pedido de senha ou de dado indevido.

Proteção contra alucinação: o erro só vale se o trecho for **copiado de uma mensagem do consultor**. Se não for, o servidor descarta o erro e conta o descarte.

Com pelo menos um erro crítico, a qualidade comercial do caso fica **limitada a 5**.

### 7. Sinais do candidato enviados ao avaliador

O servidor envia ao avaliador o que a memória do personagem registrou:
- perguntas sem resposta completa;
- objeções pendentes no fim;
- interesse, humor e intenção finais;
- se a preocupação por trás da objeção foi descoberta.

O avaliador deve confirmar tudo na transcrição antes de usar.

### Onde aparece

A devolutiva do consultor e a Central do Supervisor mostram três coisas:
- os erros críticos;
- o aviso "não se aplicou neste caso; fica fora da média";
- a lista de imprevistos e fatores do caso.

## Realismo do candidato

| Item | O que mudou |
|---|---|
| 1. Dados coerentes | O candidato IA recebe os mesmos dados do formulário: cidade, nascimento, ano do ensino médio e e-mail. Não inventa outros. |
| 2. Rotina | No horário de trabalho do perfil (ex.: 8h às 17h, fora do almoço), responde curto e às vezes demora 15 a 45 min (60% das vezes). Entre 22h e 7h, só responde de manhã. |
| 3. Preço por perfil | O momento de perguntar o preço depende do perfil. Quem resiste ao preço ou tem pressa pergunta logo; o pouco comunicativo pergunta só depois de umas 4 respostas. |
| 4. Imprevistos | Ver a tabela abaixo. |
| 5. Fatores externos | Antes de autorizar, o candidato pode trazer um fator externo (30% dos casos comerciais, fora "orçamento"): conversar em casa, esperar o salário (dia 5) ou uma oferta menor da concorrente. |
| 8. Reputação | Pergunta uma vez sobre o MEC, a validade do diploma EAD ou o Reclame Aqui. Acontece em 25% dos casos comerciais e sempre no perfil desconfiado. |
| 9. Preocupação por trás | Cada perfil tem uma preocupação mais profunda (ex.: "tá caro" escondendo medo de não conseguir pagar até o fim). Ela só aparece se o consultor perguntar de forma aberta e acolhedora. O avaliador valoriza essa descoberta em Postura consultiva. |
| 11. Outro dia | Se a conversa vira o dia, o candidato retoma com "lembra de mim?" e pode pedir para confirmar um detalhe. As travas de "pergunta repetida" não disparam nesse caso. |
| 12. Estilos variados | Os exemplos de jeito de escrever passam a ser sorteados a cada resposta. |

### Imprevistos

Um imprevisto ocorre em 25% dos casos comerciais. Ele é sorteado por tentativa e por caso, e vale nos modos IA e offline.

| Imprevisto | O que acontece | Como o consultor resolve |
|---|---|---|
| E-mail no spam | O formulário pede confirmação por e-mail, que "não chega". | Orientar a olhar o spam ou reenviar. |
| Link da prova não abre (graduação) | O candidato avisa que dá erro. | Sugerir outro navegador ou computador, ou reenviar. |
| Pix expirado ou cartão recusado (graduação) | A cobrança volta a ficar pendente. | Enviar uma nova cobrança. |
| Foto do RG ilegível | A primeira foto chega borrada e não conta como documento. | Pedir outra foto. |
| CPF digitado errado | O formulário mostra o CPF com um dígito trocado e o site recusa ("CPF inválido na Receita – simulado"). | Confirmar o CPF com o candidato. |

**Trava para não atrapalhar a avaliação:** se o consultor não resolver o e-mail ou o link, o próprio candidato resolve sozinho depois de 2 horas simuladas. Assim nenhum caso fica travado.

O avaliador recebe a lista de imprevistos e **não penaliza o consultor pelo imprevisto**. Ele avalia como o consultor reagiu.

### Outro ajuste

Perfil 9: o texto "Aceita EAD (R$ 129)" foi atualizado para R$ 156,15, o valor atual de Administração EAD na base.

## Arquivos

- `03_simulacoes_completas.html`:
  - média só dos critérios que se aplicam e teto por erro crítico;
  - devolutiva;
  - imprevistos, fatores e reputação (offline);
  - envio de `profile` e `realism` à IA.
- `ai_service.py` (versão AV3-IA-2.2): esquema de correção, sinais, rotina, preço, camadas, reputação, outro dia, fatores, imprevistos e estilos.
- `prompts/avaliador.md`, `prompts/candidato.md`: seção "V25.16".
- `supervisor.html`: exibe os erros críticos, "não se aplicou" e os imprevistos. Os campos só aparecem quando existem, então as outras avaliações não mudam.
- `conhecimento/perfis_candidatos.json`: preço do perfil 9.
- `tests/test_v2516.py` (novo); `tests/test_v2514.py`: o texto da foto foi para `rgPhotoText`.

## Verificação

- 138 testes automatizados OK.
- Navegador, servidor de teste com IA simulada:
  - imprevistos offline: e-mail no spam (resolvido pelo consultor e sozinho após 2 h), link da prova, Pix expirado com nova cobrança, RG borrado, CPF trocado com correção;
  - fator "conversar em casa" e pergunta de reputação;
  - no modo IA, o servidor aceitou `profile`/`realism` e o candidato relatou o e-mail não recebido;
  - correção: "Follow-up" ficou fora da média, o erro crítico foi registrado, o teto foi aplicado, e a devolutiva e o supervisor mostram tudo;
  - nenhum erro no console.
- Não testado com a OpenAI real: os testes usaram o simulador local.
