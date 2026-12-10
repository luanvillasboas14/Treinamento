const main=document.querySelector("#main"), nav=document.querySelector("#nav");
let state={quizzes:{},scores:{},practice:{}};
try{const saved=JSON.parse(localStorage.getItem("academia-comercial-v1"));if(saved)state={...state,...saved}}catch{}
if(state.quizRevision!==quizRevision){state.quizzes={};state.quizRevision=quizRevision}
// Aberta pelo painel: o nome do login vem em ?nome= e só preenche quando o campo ainda está vazio.
try{const nomePainel=new URLSearchParams(location.search).get("nome");if(nomePainel&&!state.collaboratorName?.trim())state.collaboratorName=nomePainel.trim().slice(0,100)}catch{}
let storageOk=true;
let approvals=new Set();
let syncTimer,syncing=false,pendingSync=false;
function save(){
 try{localStorage.setItem("academia-comercial-v1",JSON.stringify(state));storageOk=true}catch{storageOk=false}
 scheduleSync();
}
function scheduleSync(){
 if(!state.collaboratorName?.trim())return;
 pendingSync=true;
 clearTimeout(syncTimer);
 syncTimer=setTimeout(syncProgress,500);
}
async function syncProgress(){
 if(syncing||!pendingSync)return;
 pendingSync=false;
 syncing=true;
 try{
  state.supervisionDevice??=crypto.randomUUID();
  if(storageOk)localStorage.setItem("academia-comercial-v1",JSON.stringify(state));
  const response=await fetch("/api/trilha/progresso",{
   method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({name:state.collaboratorName,device:state.supervisionDevice,state})
  });
  if(response.ok){
   const info=await response.json();
   approvals=new Set(info.approvals??[]);
   const focused=document.activeElement;
   if(!focused?.matches?.("input, textarea, select"))render();
   else refreshTrainingGate();
  }
  const status=document.querySelector("#supervision-status");
  if(status)status.textContent=response.ok?"Progresso compartilhado com a supervisão.":"Progresso salvo neste navegador. A sincronização está indisponível.";
 }catch{
  const status=document.querySelector("#supervision-status");
  if(status)status.textContent="Sincronização indisponível. Reabra a trilha para tentar novamente.";
 }finally{
  syncing=false;
  if(pendingSync)scheduleSync();
 }
}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const complete=i=>approvals.has(i)&&trainingDayStatus(state,i).eligible;
const canOpen=i=>Array.from({length:i},(_,n)=>n).every(complete);
function gateMessage(i){
 const s=trainingDayStatus(state,i),total=days[i].quiz.length;
 if(complete(i))return "Dia liberado pela supervisão.";
 if(!s.eligible)return `${s.correct}/${total} acertos. Para liberar este dia, acerte pelo menos ${s.required}/${total}, escreva sua prática e marque como concluída.${s.simulator?"":" A avaliação também exige 80% no primeiro caso de cada atividade."}`;
 return state.collaboratorName?.trim()?"Requisitos atingidos. Aguardando liberação da supervisão.":"Requisitos atingidos. Preencha seu nome na visão geral para enviar a prática à supervisão.";
}
function refreshTrainingGate(){
 const panel=document.querySelector("[data-training-gate]");
 if(!panel)return;
 const i=Number(panel.dataset.trainingGate);
 panel.textContent=gateMessage(i);
 const next=document.querySelector("[data-next-day]");
 if(next)next.disabled=!complete(i);
}
let session=null;
function route(){const key=location.hash.slice(1);return (/^(dia-[1-5]|simulador|pipeline|atendimento-ia)$/.test(key)||(siaaModuleEnabled&&key==="siaa"))?key:"inicio"}
function button(label,target,style="ghost"){return `<button class="${style}" data-go="${target}">${label}</button>`}
function hero(tag,title,desc,extra=""){return `<section class="hero"><div class="eyebrow">${tag}</div><h1>${title}</h1><p>${desc}</p>${extra}</section>`}
function renderProducts(){
 return `<section class="panel"><h2>Formações e áreas de estudo</h2><h3>Ranking de matrículas · Etapa Ganho</h3><p class="muted">Matrículas de 04/11 a 03/12/2026 · Pipeline Principal do Bwipo</p><p>Na graduação, a <strong>licenciatura</strong> forma para a docência, o <strong>bacharelado</strong> aprofunda uma área profissional e o <strong>tecnólogo</strong> é uma graduação voltada à aplicação profissional em um campo específico. A <strong>especialização</strong> aprofunda um campo após a graduação. O <strong>MBA</strong> é uma pós-graduação lato sensu com foco em gestão e aplicação executiva.</p>

 ${productGroups.map(group=>`<section><h3>${group.title}</h3><p>${group.area}</p>
 <div class="rank-chart">${group.courses.map((course,index)=>`<details class="rank-entry rank-${index+1}"><summary><span class="rank-place">${index+1}º</span><span>${course.name}</span></summary><div class="rank-details">
 <p><strong>Oferta no catálogo:</strong> ${course.offer}</p>
 <p><strong>O que se estuda:</strong> ${course.study}</p>
 <p><strong>Pergunta para qualificar:</strong> ${course.ask}</p>
 <p><a href="${course.url}" target="_blank" rel="noopener">Consultar ficha na Eduit</a></p></div></details>`).join("")}</div></section>`).join("")}
 <p class="muted">Em atendimento, confirme turma, modalidade, requisitos e condições de cobrança na oferta vigente.</p></section>`;
}
function renderVideos(){
 return `<section class="panel"><h2>Gravação do SIAA</h2><p class="muted">A gravação mantém as falas originais com uma nova voz.</p>
 <video id="siaa-video" controls playsinline preload="metadata" aria-label="Videoaula do SIAA e Bwipo"><source src="/media/siaa-processos.mp4" type="video/mp4"><track kind="captions" src="/media/siaa-processos.vtt" srclang="pt-BR" label="Resumo em português"></video>
 <details><summary>Capítulos e resumo</summary><ol>${videoChapters.map(c=>`<li><button class="ghost" data-video-time="${c.start}">${esc(c.title)}</button><p>${esc(c.text)}</p></li>`).join("")}</ol></details></section>`;
}
function render(){
 const page=route(),count=days.filter((_,i)=>complete(i)).length;
 document.querySelector("#bar").value=count;
 document.querySelector("#progress").textContent=`${count} de 5 dias concluídos${storageOk?"":" · progresso temporário"}`;
 nav.innerHTML=[["inicio","Visão geral"],...days.map((d,i)=>[`dia-${i+1}`,d.short,i]),["simulador","Simulador"],["atendimento-ia","Atendimento com IA"],["pipeline","Guia do Pipeline"],...(siaaModuleEnabled?[["siaa","SIAA"]]:[])].map(([id,label,i])=>`<button data-go="${id}" aria-current="${page===id}">${i===undefined?"":`<span class="number">${complete(i)?"✓":i+1}</span>`}${label}</button>`).join("");
 if(page==="inicio"){
  const next=days.findIndex((_,i)=>!complete(i));
  main.innerHTML=hero("Trilha de 5 dias · 30 horas","Do primeiro contato à matrícula","Aprenda a apresentar os produtos Cruzeiro, conduzir a inscrição e registrar cada avanço no Pipeline Principal do Bwipo.",`<div class="collaborator-field"><label for="collaborator-name">Nome do colaborador</label><input id="collaborator-name" type="text" autocomplete="name" value="${esc(state.collaboratorName??"")}"><span id="collaborator-status" role="status"></span><span id="supervision-status" role="status">Ao preencher o nome, suas respostas e seu progresso são compartilhados com a supervisão.</span></div>${button(next<0?"Revisar a trilha":"Continuar treinamento",`dia-${next<0?1:next+1}`,"action")}`)+`<h2>Cronograma</h2><div class="grid">${days.map((d,i)=>`<article class="card"><div class="eyebrow">Dia ${i+1} · ${complete(i)?"Concluído":"6 horas"}</div><h3>${d.title}</h3><p class="muted">${d.desc}</p>${button("Abrir dia "+(i+1),`dia-${i+1}`)}</article>`).join("")}</div><section class="panel"><h2>Prática no Pipeline Principal</h2><p class="muted">Pratique 15 atendimentos em três atividades, com decisões de conversa, movimentação de etapa e devolutiva por resposta.</p>${button("Abrir simulador","simulador","action")}</section>`;
 }else if(page.startsWith("dia-")){
  const i=Number(page.at(-1))-1,d=days[i];
  if(!canOpen(i)){
   const pending=days.findIndex((_,n)=>!complete(n));
   main.innerHTML=hero(`Dia ${i+1}`,d.title,"Este dia aguarda a conclusão e a liberação das etapas anteriores.")+`<section class="panel"><p>Complete o Dia ${pending+1} e aguarde a supervisão liberar seu avanço.</p><div class="toolbar">${button("Voltar ao dia pendente",`dia-${pending+1}`)}<button class="ghost" data-refresh-approval>Verificar liberação</button></div></section>`;
   return;
  }
  main.innerHTML=hero(`Dia ${i+1} · 6 horas`,d.title,d.desc)+`<section class="panel"><h2>Agenda</h2><p class="muted">6 horas de atividades. Os intervalos podem ser programados à parte.</p><ul>${d.agenda.map(a=>`<li>${a}</li>`).join("")}</ul></section>${i===0?renderProducts():""}<section class="panel"><h2>Lições</h2>${d.lessons.map(([title,body],n)=>`<details ${n===0?"open":""}><summary>${title}</summary>${(Array.isArray(body)?body:[body]).map(paragraph=>`<p>${esc(paragraph)}</p>`).join("")}</details>`).join("")}</section><section class="panel"><h2>Prática</h2><p>${d.task}</p><div class="practice-writing"><label for="practice-draft"><strong>Sua resposta prática</strong></label><textarea id="practice-draft" rows="8" data-day="${i}" aria-describedby="practice-draft-status">${esc(trainingDayStatus(state,i).draft??"")}</textarea><p id="practice-draft-status" class="muted" role="status">A resposta é salva no navegador e enviada à supervisão quando você informa seu nome.</p></div>${i>=2?button("Abrir simulador","simulador"):""} ${i>=2?button("Consultar etapas","pipeline"):""}<p><label><input type="checkbox" data-practice="${i}" style="width:auto" ${state.practice[i]?"checked":""}> Concluí a atividade prática deste dia</label></p></section><section class="panel"><h2>Teste rápido</h2>${d.quiz.map(([q,options,right,tip],n)=>{const a=state.quizzes[i]?.[n];return `<h3>${q}</h3><div class="answers">${options.map((o,k)=>`<button data-quiz="${i},${n},${k}" aria-pressed="${a===k}" class="${a===k?"chosen":""}">${o}</button>`).join("")}</div>${a!==undefined?`<p class="feedback ${a===right?"good":""}" role="status">${a===right?"Correto. ":"Tente novamente. "}${tip}</p>`:""}`}).join("")}<div class="toolbar"><strong data-training-gate="${i}" role="status">${gateMessage(i)}</strong></div><div class="toolbar"><button class="ghost" data-refresh-approval>Verificar liberação</button>${i===4?button("Ver visão geral","inicio"):`<button class="action" data-go="dia-${i+2}" data-next-day ${complete(i)?"":"disabled"}>Abrir próximo dia</button>`}</div></section>`;
 }else if(page==="pipeline"){
  main.innerHTML=hero("CRM Bwipo","Guia do Pipeline Principal","Consulte o que verificar e registrar em cada etapa.")+`<section class="panel"><h2>Etapas do funil</h2><p class="muted">Critérios propostos para treinamento. Siga a forma de ingresso e as automações aplicáveis ao card.</p>${stages.map(([a,b])=>`<details><summary>${a}</summary><p>${b}</p></details>`).join("")}</section>`;
 }else if(page==="siaa"){
  main.innerHTML=hero("Módulo de treinamento","SIAA","Da consulta da inscrição à conferência do pagamento e da matrícula.")+renderVideos();
 }else if(page==="atendimento-ia")renderLive();else renderSim();
}
let liveId=0,liveReady=null,liveBusy=false,liveError="",liveDraft="";
function liveCard(){
 state.liveCards??={};
 return state.liveCards[liveId]??={stage:liveCases[liveId].stage,history:[]};
}
async function checkLive(){
 try{const r=await fetch("/api/trilha/atendimento-ia");liveReady=r.ok&&(await r.json()).ready===true}
 catch{liveReady=false}
 if(route()==="atendimento-ia")renderLive();
}
function renderLive(){
 const scenario=liveCases[liveId],card=liveCard();
 main.innerHTML=hero("Pipeline Principal · Treinamento","Atendimento com IA","Converse com um candidato fictício e mova o card no fluxo de treinamento.")+
 `<section class="panel"><label for="live-case"><strong>Caso</strong></label><select id="live-case" ${liveBusy?"disabled":""}>${liveCases.map((c,i)=>`<option value="${i}" ${i===liveId?"selected":""}>${esc(c.name)} · ${esc(c.title)}</option>`).join("")}</select>
 <p><label for="live-stage"><strong>Etapa do card</strong></label><select id="live-stage">${stages.map(([name])=>`<option ${card.stage===name?"selected":""}>${esc(name)}</option>`).join("")}</select></p>
 <h2>Conversa com ${esc(scenario.name)}</h2><div class="message"><strong>Candidato</strong><br>${esc(scenario.opening)}</div>
 ${card.history.map(turn=>`<div class="message"><strong>${turn.role==="user"?"Consultor":"Candidato"}</strong><br>${esc(turn.text)}</div>`).join("")}
 <form id="live-form" class="stack"><label for="live-text">Sua mensagem</label><textarea id="live-text" rows="3" maxlength="2000" required ${liveBusy?"disabled":""}>${esc(liveDraft)}</textarea>
 <p class="muted" role="status">${esc(liveError||(liveBusy?"O candidato está respondendo…":liveReady===null?"Verificando disponibilidade da IA…":liveReady?"Use apenas informações fictícias. A supervisão pode consultar o histórico sincronizado.":"A conversa em tempo real aguarda ativação da IA."))}</p>
 <button class="action" ${liveBusy||!liveReady?"disabled":""}>Enviar mensagem</button></form>
 <div class="toolbar">${button("Consultar etapas","pipeline")}${button("Voltar ao simulador","simulador")}</div></section>`;
}
document.addEventListener("change",event=>{
 if(event.target.id==="live-case"){liveId=Number(event.target.value);liveError="";liveDraft="";renderLive()}
 if(event.target.id==="live-stage"){liveCard().stage=event.target.value;save()}
});
document.addEventListener("input",event=>{if(event.target.id==="live-text")liveDraft=event.target.value});
document.addEventListener("submit",async event=>{
 if(event.target.id!=="live-form")return;
 event.preventDefault();
 const value=liveDraft.trim(),card=liveCard();
 if(liveBusy||!liveReady||!value)return;
 if(card.history.length>=60){liveError="Este caso atingiu o limite de 30 mensagens do consultor.";renderLive();return}
 const history=[...card.history,{role:"user",text:value}];
 liveBusy=true;liveError="";renderLive();
 try{
  const response=await fetch("/api/trilha/atendimento-ia",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({caseId:liveId,history,device:state.supervisionDevice??"",name:state.collaboratorName??""})});
  const result=await response.json();
  if(!response.ok)throw new Error(result.error);
  card.history=[...history,{role:"assistant",text:result.reply}];
  liveDraft="";save();
 }catch(error){liveError=error.message||"Não foi possível enviar a mensagem."}
 finally{liveBusy=false;if(route()==="atendimento-ia"){renderLive();document.querySelector("#live-text")?.focus()}}
});
function renderSim(){
 const intro=hero("Prática interativa","Simulador de atendimento","Escolha a resposta, registre a etapa seguinte e confira a devolutiva.");
 if(!session){main.innerHTML=intro+`<div class="toolbar">${button("Abrir atendimento com IA","atendimento-ia")}</div><h2>Escolha um caso</h2>${caseGroups.map(({title,ids})=>`<section><h3>${title}</h3><div class="grid">${ids.map(i=>{const c=cases[i];return `<article class="card"><h3>${c.title}</h3><p class="muted">${c.steps.length} decisões de atendimento · ${state.scores[i]===undefined?"Ainda sem tentativa":`Melhor resultado: ${state.scores[i]}%`}</p><button class="action" data-case="${i}">${state.scores[i]===undefined?"Iniciar caso":"Praticar novamente"}</button></article>`}).join("")}</div></section>`).join("")}`;return}
 const {id,index,score,checked}=session,c=cases[id];
 if(index===c.steps.length){
  const pct=Math.round(100*score/(2*c.steps.length));
  main.innerHTML=intro+`<section class="panel"><div class="eyebrow">Caso concluído</div><h2>${c.title} · ${pct}%</h2><p>${score} de ${2*c.steps.length} pontos. Cada rodada vale um ponto pela resposta e um pela etapa.</p><div class="toolbar"><button class="action" data-case="${id}">Refazer caso</button><button class="ghost" data-case-list>Ver outros casos</button>${button("Ir para avaliação","dia-5")}</div></section>`;return;
 }
 const [stage,message,prompt,options,right,target,tip]=c.steps[index];
 main.innerHTML=intro+`<section class="panel"><div class="flow"><span class="chip">${c.title}</span><span class="chip">Decisão ${index+1} de ${c.steps.length}</span><span class="chip">Etapa atual · ${stage}</span></div><div class="message"><b>Candidato</b><br>${message}</div><form id="decision" class="stack"><label for="answer">${prompt}</label><select id="answer" name="answer" required ${checked?"disabled":""}><option value="">Selecione uma resposta</option>${options.map((o,n)=>`<option value="${n}" ${checked?.answer===n?"selected":""}>${o}</option>`).join("")}</select><label for="stage">Em qual etapa o card deve ficar após sua ação?</label><select id="stage" name="stage" required ${checked?"disabled":""}><option value="">Selecione a etapa</option>${stages.map(([s])=>`<option ${checked?.stage===s?"selected":""}>${s}</option>`).join("")}</select>${checked?`<div class="feedback ${checked.answer===right&&checked.stage===target?"good":""}" role="status"><strong>${checked.answer===right?"Resposta correta.":"Resposta esperada: "+options[right]+"."}</strong> ${tip}<br><strong>Etapa esperada:</strong> ${target}.${checked.stage===target?" Você acertou a etapa.":""}</div><button class="action" type="button" data-next>${index+1===c.steps.length?"Ver resultado":"Continuar atendimento"}</button>`:`<button class="action">Conferir decisão</button>`}</form><div class="toolbar"><button class="ghost" data-case-list>Voltar aos casos</button></div></section>`;
}
function go(id){if(route()===id){render();main.focus();return}location.hash=id}
function focusAfter(selector){main.querySelector(selector)?.focus()}
document.addEventListener("click",event=>{
 const b=event.target.closest("button");if(!b)return;
 if(b.hasAttribute("data-refresh-approval")){scheduleSync();return}
 if(b.dataset.go){go(b.dataset.go);return}
 if(b.dataset.videoTime!==undefined){const player=document.querySelector("#siaa-video");if(player){player.currentTime=Number(b.dataset.videoTime);player.focus()}return}
 if(b.dataset.quiz){const [i,n,k]=b.dataset.quiz.split(",").map(Number);state.quizzes[i]??={};state.quizzes[i][n]=k;save();render();focusAfter(`[data-quiz="${i},${n},${k}"]`);return}
 if(b.hasAttribute("data-case")){session={id:Number(b.dataset.case),index:0,score:0,checked:null};render();focusAfter("#answer");return}
 if(b.hasAttribute("data-case-list")){session=null;render();focusAfter("[data-case]");return}
 if(b.hasAttribute("data-next")&&session?.checked){
  session.index++;session.checked=null;
  const length=cases[session.id].steps.length;
  if(session.index===length){const pct=Math.round(100*session.score/(2*length));state.scores[session.id]=Math.max(pct,state.scores[session.id]??0);save()}
  render();focusAfter(session.index===length?"[data-case]":"#answer");
 }
});
document.addEventListener("input",event=>{
 if(event.target.id==="collaborator-name"){
  state.collaboratorName=event.target.value;
  save();
  document.querySelector("#collaborator-status").textContent=storageOk?"":"O navegador não conseguiu salvar o nome.";
  return;
 }
 if(event.target.id!=="practice-draft")return;
 state.practiceDrafts??={};
 state.practiceDrafts[event.target.dataset.day]=event.target.value;
 refreshTrainingGate();
 save();
 const status=document.querySelector("#practice-draft-status");
 const message=storageOk?"O texto é salvo neste navegador.":"O navegador não conseguiu salvar o texto. Copie sua resposta antes de sair.";
 if(status.textContent!==message)status.textContent=message;
});
document.addEventListener("change",event=>{if(event.target.matches("[data-practice]")){const i=event.target.dataset.practice;state.practice[i]=event.target.checked;save();render();focusAfter(`[data-practice="${i}"]`)}});
document.addEventListener("submit",event=>{
 if(event.target.id!=="decision"||!session||session.checked)return;
 event.preventDefault();const data=new FormData(event.target),answer=Number(data.get("answer")),stage=data.get("stage");
 const step=cases[session.id].steps[session.index];
 session.score+=Number(answer===step[4])+Number(stage===step[5]);session.checked={answer,stage};render();focusAfter("[data-next]");
});
window.addEventListener("hashchange",()=>{render();window.scrollTo(0,0);main.focus()});
render();
scheduleSync();
checkLive();
