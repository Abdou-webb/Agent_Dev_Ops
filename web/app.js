const $ = s => document.querySelector(s)
const main = $('main'), dialog = $('dialog')
const paths = {
  overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  incidents:'M12 3 2 21h20L12 3z M12 10v4m0 3v.2',
  analyze:'M4 6l6 6-6 6m9 0h7',
  evaluation:'M4 20V10m7 10V4m7 16v-7',
  audit:'M3 12a9 9 0 1 0 2-6L3 9m0-6v6h6m3-2v5l4 2',
  branch:'M6 3v12m0 0a3 3 0 1 0 .1 0M6 15q12 0 12-7m0 0a3 3 0 1 0-.1 0',
  box:'M12 2 2 7v10l10 5 10-5V7z M2 7l10 5 10-5M12 12v10M7 4.5l10 5',
  arrow:'M4 12h16m-6-6 6 6-6 6', next:'m9 6 6 6-6 6',prev:'m15 6-6 6 6 6',
  out:'M6 18 18 6M6 6h12v12',close:'M5 5l14 14M19 5 5 19',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  run:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M10 8l6 4-6 4z',
  check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
  down:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  cross:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9l6 6m0-6-6 6',
  plus:'M12 5v14M5 12h14'
}
function icon(name,size=18){
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
}
const routes = {overview:'Vue d’ensemble',incidents:'Incidents',analyze:'Analyser un log',evaluation:'Évaluation',audit:'Journal d’audit'}
const cats = {
  dependency:['Dépendances','#6757e8'],config:['Configuration','#3387ed'],test:['Tests','#0da999'],
  permission:['Permissions','#ea8953'],infra:['Infrastructure','#df608e'],timeout:['Délai dépassé','#c79b18'],
  lint:['Lint','#9b72dd'],build:['Compilation','#637790'],other:['Non classé','#778197']
}
const titles = {'case-01':'Échec du test d’addition','case-02':'Division par zéro','case-03':'Version de requests introuvable',
 'case-04':'Paquet absent de PyPI','case-05':'Module FastAPI manquant','case-06':'Erreurs de style Flake8',
 'case-07':'Erreur de syntaxe Python','case-08':'Secret DEPLOY_KEY absent','case-09':'Script de déploiement introuvable',
 'case-10':'Accès refusé à GitHub Actions','case-11':'Échec de résolution DNS','case-12':'Temps d’exécution dépassé'}
const esc = v => String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const pct = n => (100*n).toLocaleString('fr-FR',{maximumFractionDigits:1})+' %'
const date = d => new Date(d).toLocaleString('fr-FR',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})
const badge = c => `<span class="badge" style="--c:${cats[c]?.[1]||'#667085'}">${esc(cats[c]?.[0]||c)}</span>`
let db, rows, current, route, page=0, filter='', query='', run='', revision=0
async function api(path, data){
  const response = await fetch('/api/'+path,data ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)} : {})
  const value = await response.json()
  if(!response.ok) throw new Error(value.error)
  return value
}
function heading(sub,action=''){
  return `<div class="heading"><div><h1>${routes[route]}</h1><p>${sub}</p></div>${action}</div>`
}
function kpi(name,value,suffix,glyph,color){
  return `<article class="card metric"><span class="tile" style="--c:${color}">${icon(glyph,23)}</span><div><small>${name}</small><div class="number">${value} <em>${suffix}</em></div></div></article>`
}
function list(items){
  if(!items.length) return '<div class="empty">Aucun incident pour cette recherche. <button data-action="reset">Réinitialiser</button></div>'
  return items.map(r=>`<button class="row" data-id="${r.incident_id}">
    <span class="failure">${icon('cross',19)}</span><span class="subject"><strong>${esc(titles[r.job_name]||r.job_name)}</strong>
    <small>${esc(r.job_name)} &nbsp;·&nbsp; #${r.workflow_run_id}</small></span>
    ${badge(r.failure_category)}<time>${date(r.run_created_at)}</time>${icon('next',16)}</button>`).join('')
}
function distribution(){
  let offset=0, segments='', legend=''
  for(const [key,[label,color]] of Object.entries(cats)){
    const count=rows.filter(r=>r.failure_category===key).length
    if(!count) continue
    const width=100*count/rows.length
    segments+=`<circle cx="90" cy="90" r="72" pathLength="100" stroke="${color}" stroke-dasharray="${width-.55} 100" stroke-dashoffset="${-offset}" />`
    offset+=width
    legend+=`<button class="legend" data-filter="${key}"><i style="background:${color}"></i>${label}<b>${count}</b></button>`
  }
  return `<section class="card breakdown"><h2>Répartition des échecs</h2><div class="ring"><svg viewBox="0 0 180 180" fill="none" stroke-width="23" aria-hidden="true">${segments}</svg><div>${rows.length}<small>incidents</small></div></div><div class="keys">${legend}</div></section>`
}
function overview(){
  const runs=new Set(rows.map(r=>r.workflow_run_id)).size
  const cases=new Set(rows.map(r=>r.job_name)).size
  main.innerHTML=heading('Diagnostic des pipelines CI/CD · GitHub Actions',`<a class="primary" href="#analyze">${icon('plus')} Analyser un log</a>`)+
    `<div class="metrics">
    ${kpi('Jobs collectés',db.jobs,'','box','#6056dc')}
    ${kpi('Incidents',rows.length,'','cross','#e34d61')}
    ${kpi('Scénarios',cases,'','branch','#2582d8')}
    ${kpi('Runs en échec',runs,'','run','#099883')}</div>
    <div class="grid"><section class="card"><div class="bar"><h2>Incidents récents</h2><a class="link" href="#incidents">Tout voir ${icon('arrow',16)}</a></div>
    ${list(rows.slice(0,6))}</section>${distribution()}</div>
    <section class="card summary"><div class="bar"><h2>Performance sur les scénarios</h2><a class="link" href="#evaluation">Détails ${icon('arrow',16)}</a></div>${scores()}</section>`
}
function incidents(){
  const options=[...new Set(rows.map(r=>r.workflow_run_id))]
  main.innerHTML=heading('Sélectionne un job pour examiner les preuves et le correctif de référence.')+
  `<div class="tools"><label class="search">${icon('search')}<input id="q" type="search" placeholder="Rechercher un incident…" aria-label="Rechercher"></label>
  <select id="category" aria-label="Catégorie"><option value="">Toutes les catégories</option>${Object.entries(cats).filter(([k])=>rows.some(r=>r.failure_category===k)).map(([k,[label]])=>`<option value="${k}">${label}</option>`).join('')}</select>
  <select id="run" aria-label="Exécution"><option value="">Tous les runs</option>${options.map(n=>`<option value="${n}">#${n}</option>`).join('')}</select></div><section class="card" id="results"></section>`
  $('#category').value=filter
  $('#q').value=query
  $('#run').value=run
  $('.tools').oninput=()=>{query=$('#q').value; filter=$('#category').value; run=$('#run').value; page=0; results()}
  results()
}
function results(){
  const matches=rows.filter(r=>(!filter||r.failure_category===filter)&&(!run||String(r.workflow_run_id)===run)&&
    [r.job_name,titles[r.job_name],r.workflow_run_id,r.incident_id,r.failure_category,cats[r.failure_category]?.[0]].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
  const start=page*10
  $('#results').innerHTML=list(matches.slice(start,start+10))+`<div class="bar"><small>${matches.length?start+1:0}–${Math.min(start+10,matches.length)} sur ${matches.length}</small><div class="flex"><button data-action="prev" aria-label="Précédent" ${page?'':'disabled'}>${icon('prev')}</button><button data-action="next" aria-label="Suivant" ${start+10>=matches.length?'disabled':''}>${icon('next')}</button></div></div>`
}
function scores(){
  return '<div class="scores">'+Object.entries(db.metrics).map(([k,m])=>`<div><div class="between"><strong>${k==='rules'?'Règles':'Similarité TF-IDF'}</strong><b>${pct(m.accuracy)}</b></div>
  <div class="track"><div style="width:${m.accuracy*100}%;background:${k==='rules'?'#665afa':'#0da999'}"></div></div>
  <small>${m.correct} / ${m.count} corrects · Couverture ${pct(m.coverage)}</small></div>`).join('')+'</div>'
}
function evaluation(){
  const {rules,similar}=db.metrics
  main.innerHTML=heading('Résultats enregistrés sur les échecs provoqués en sandbox.',`<button data-action="metrics">${icon('down')} Exporter en JSON</button>`)+
  `<section class="card pad"><h2>Exactitude par méthode</h2>${scores()}<p>Chaque scénario a été répété cinq fois. La recherche exclut les copies du scénario analysé et s’abstient sous un score de 0,15. Les règles et le seuil ont été définis sur ces cas connus. Ces résultats ne mesurent pas la performance en production.</p></section>
  <section class="card pad"><h2>Rappel par catégorie</h2><div class="scroll"><table><thead><tr><th>Catégorie</th><th>Incidents</th><th>Règles</th><th>Similarité</th></tr></thead><tbody>
  ${Object.entries(rules.by_category).filter(([,m])=>m.support).map(([c,m])=>`<tr><td>${badge(c)}</td><td>${m.support}</td><td>${pct(m.recall)}</td><td>${pct(similar.by_category[c].recall)}</td></tr>`).join('')}</tbody></table></div></section>`
}
function analyze(){
  main.innerHTML=heading('Analyse locale, sans envoi à un service externe.')+`
  <form id="analyze" class="card pad"><div class="bar"><h2><label for="log">Log du pipeline</label></h2><button type="button" data-action="example">Charger un exemple</button></div>
  <textarea required id="log" maxlength="100000" spellcheck="false" placeholder="Colle ici la sortie du job en échec…"></textarea>
  <div class="bar"><label class="file">Importer un fichier <input type="file" accept=".txt,.log,text/plain"></label>
  <button class="primary">${icon('analyze')} Lancer le diagnostic</button></div><p role="alert"></p></form>`
  const field=$('#log'), error=$('[role=alert]')
  $('.file input').onchange=async e=>{
    const file=e.target.files[0]
    if(!file)return
    field.value=''
    try{
      if(file.size>400000)throw Error('Fichier trop volumineux.')
      const content=await file.text()
      if(content.length>100000)throw Error('Limite de 100 000 caractères.')
      field.value=content
      error.textContent=''
    }catch(err){error.textContent=err.message}
  }
  $('#analyze').onsubmit=e=>{e.preventDefault();show(null,field.value)}
}
function dialogHeader(title){
  return `<div class="bar"><h2 id="dialogTitle">${esc(title)}</h2><button aria-label="Fermer" data-action="close">${icon('close')}</button></div>`
}
async function show(row,log){
  const key=++revision
  const title=row?titles[row.job_name]||row.job_name:'Diagnostic du log'
  const panel=$('#detail')
  panel.innerHTML=dialogHeader(title)+'<p role="status">Analyse en cours…</p>'
  if(!dialog.open)dialog.showModal()
  dialog.scrollTop=0
  try{
    const d=await (row?api('incidents/'+row.incident_id):api('analyze',{log}))
    if(key!==revision)return
    current=d
    panel.innerHTML=dialogHeader(title)+`
    <div class="flex wrap">${badge(d.failure_category)}<small>${row?esc(row.job_name)+' · '+esc(d.failed_step)+' · #'+row.workflow_run_id:'Analyse par règles'}</small></div>
    <h3>${d.failure_category==='other'?'Aucune règle reconnue · dernières lignes':'Preuves du diagnostic'}</h3>
    <pre>${esc(d.evidence.join('\n')||'Aucune ligne exploitable après nettoyage.')}</pre>
    ${row?`<div class="reference"><strong>Référence du scénario</strong><p>${esc(d.reference.root_cause)}</p><b>Correctif proposé</b><p>${esc(d.reference.proposed_remediation)}</p></div>`:''}
    <details><summary>Log nettoyé (${d.lines.length} lignes)</summary><pre>${esc(d.lines.join('\n'))}</pre></details>
    <details open><summary>Incidents similaires (${d.similar.length})</summary>
    ${d.similar.map(n=>`<button class="neighbor" data-id="${n.incident_id}">${badge(n.failure_category)} <span>${esc(n.root_cause)}</span><b>${pct(n.score)}</b></button>`).join('')||'<p>Aucun incident ne dépasse le seuil de similarité de 0,15.</p>'}</details>
    ${row?`<details><summary>Simuler une action GitHub</summary>
    <form id="simulate"><p>La décision est journalisée localement. Aucune requête n’est envoyée à GitHub.</p>
    <select aria-label="Action" id="action"><option value="comment">Commenter une PR</option><option value="rerun">Relancer le job</option></select>
    <input id="pr" type="number" min="1" max="999999999" required placeholder="Numéro de PR" aria-label="Numéro de PR">
    <input id="approver" maxlength="80" required placeholder="Nom de l’approbateur" aria-label="Nom de l’approbateur"><button>Approuver la simulation</button><output role="status"></output></form></details>`:''}
    <button class="primary" data-action="export">${icon('down')} Exporter le diagnostic JSON</button>`
    if(row){
      $('#action').onchange=e=>{$('#pr').disabled=$('#pr').hidden=e.target.value==='rerun'}
      $('#simulate').onsubmit=async e=>{
        e.preventDefault()
        const out=$('output'), btn=e.submitter
        btn.disabled=true
        try{
          const res=await api('simulate',{id:row.incident_id,action:$('#action').value,pr:Number($('#pr').value),approver:$('#approver').value})
          out.textContent=(res.result==='refused'?'Refus · ':'Simulation · ')+res.policy_rule
        }catch(err){out.textContent=err.message}
        finally{btn.disabled=false}
      }
    }
  }catch(err){if(key===revision)panel.innerHTML=dialogHeader(title)+'<p role="alert">'+esc(err.message)+'</p>'}
}
async function audit(){
  const data=await api('audit')
  if(route!=='audit')return
  main.innerHTML=heading('Les 200 dernières décisions enregistrées sur cette machine.',`<button data-action="refresh">Actualiser</button>`)+
  '<section class="card">'+(data.map(r=>`<div class="entry"><div><strong>${esc(r.action==='comment'?'Commentaire de PR':'Relance')} · ${esc(({dry_run:'Simulation',refused:'Refus',executed:'Exécution',failed:'Échec'})[r.result]||r.result)}</strong><p>${esc(r.policy_rule)}</p><small>${esc(r.approver||'Sans approbation')} · #${esc(r.run_id)}</small></div><time>${date(r.timestamp)}</time></div>`).join('')||'<div class="empty">Aucune action enregistrée. Ouvre un incident pour simuler une action GitHub.</div>')+'</section>'
}
function download(name,data){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  a.download=name+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function reset(){ page=0; filter=query=run='' }
document.addEventListener('click',e=>{
  const el=e.target.closest('button,a')
  if(!el)return
  const d=el.dataset
  if(d.id)return show(rows.find(r=>r.incident_id===d.id))
  if(d.filter){reset(); filter=d.filter; location.hash='incidents'; return}
  if(el.hash==='#incidents'){reset(); if(route==='incidents')incidents()}
  switch(d.action){
    case 'prev': case 'next': page+=d.action==='next'?1:-1;results();window.scrollTo(0,0);break
    case 'reset':reset();incidents();break
    case 'example':$('#log').value="Traceback (most recent call last):\n  File \"app.py\", line 1, in <module>\n    import fastapi\nModuleNotFoundError: No module named 'fastapi'";break
    case 'close':dialog.close();break
    case 'metrics':download('evaluation',db.metrics);break
    case 'export':download('diagnostic',current);break
    case 'refresh':render();break
  }
})
dialog.onclose=()=>{revision++;current=null;$('#detail').replaceChildren();if(route==='audit')render()}
async function render(){
  if(dialog.open)dialog.close()
  route=Object.hasOwn(routes,location.hash.slice(1))?location.hash.slice(1):'overview'
  document.title=routes[route]+' · Agent DevOps'
  $('nav').innerHTML=Object.entries(routes).map(([key,label])=>
    `<a href="#${key}" ${key===route?'aria-current="page"':''}>${icon(key,19)}${label}${key==='incidents'?'<span>'+rows.length+'</span>':''}</a>`).join('')
  window.scrollTo(0,0)
  try{await ({overview,incidents,analyze,evaluation,audit})[route]()}
  catch(err){main.innerHTML='<p role="alert">'+esc(err.message)+'</p><button data-action="refresh">Réessayer</button>'}
}
async function start(){
  $('#git').innerHTML=icon('branch')
  $('#github').innerHTML+=icon('out',16)
  try{
    db=await api('overview')
    rows=db.incidents.sort((a,b)=>b.run_created_at.localeCompare(a.run_created_at))
    window.onhashchange=render
    await render()
  }catch(err){main.innerHTML='<p role="alert">Impossible de charger les données locales.</p><a href="/">Réessayer</a>'}
}
start()
