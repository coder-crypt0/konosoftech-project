const $ = id => document.getElementById(id);
let analysis = null, cy = null, activeTab = 'relations';
const colors = {Person:'#315b8c',Organization:'#398370',Place:'#b87832',Concept:'#7c68a2',Object:'#7c68a2',Event:'#7c68a2'};
const esc = text => String(text ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const label = id => analysis.nodes.find(n => n.id === id)?.label || id;
const time = seconds => seconds == null ? 'Untimed transcript' : `${Math.floor(seconds/60)}:${String(Math.floor(seconds%60)).padStart(2,'0')}`;
function citation(e) {
  const stamp = e.start == null ? `Sentence ${e.sentence_id + 1} · untimed` : `${time(e.start)}–${time(e.end)} · caption cue`;
  const link = e.start != null && analysis.source.video_id ? ` <a target="_blank" rel="noreferrer" href="https://www.youtube.com/watch?v=${encodeURIComponent(analysis.source.video_id)}&t=${Math.floor(e.start)}">Play ↗</a>` : '';
  return `<div class="evidence">${esc(e.text)}<small>${stamp}${link}</small></div>`;
}
async function api(path, body) {
  const response = await fetch(path, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Check the input and try again.');
  return result;
}
$('source-mode').addEventListener('change', () => {
  const selected = $('source-mode').value === 'published' ? 'demo' : $('source-mode').value;
  ['demo','youtube','text'].forEach(mode => $(`${mode}-input`).hidden = selected !== mode);
});
$('file-input').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  if (file.size > 220000) { $('status').textContent = 'File too large. Import a shorter transcript.'; return; }
  $('transcript').value = await file.text();
  $('transcript-title').value = file.name.replace(/\.(txt|srt|vtt)$/i,'');
});
$('generate').addEventListener('click', async () => {
  $('generate').disabled = true; $('generate').textContent = 'Processing…';
  $('status').classList.remove('error'); $('status').textContent = 'Reading transcript and extracting entities…';
  try {
    analysis = await api('/api/analyze',{mode:$('source-mode').value,url:$('video-url').value,text:$('transcript').value,title:$('transcript-title').value || 'Imported transcript',max_nodes:Number($('node-limit').value)});
    const stats = analysis.stats;
    $('metrics').hidden = false;
    $('metrics').innerHTML = [[stats.nodes,'Entities'],[stats.dependency_relations,'Parsed relations'],[stats.cooccurrences,'Context links'],[stats.sentences,'Sentences'],[stats.processing_seconds+'s','Processing time']].map(([v,k]) => `<div class="metric"><strong>${v}</strong><span>${k}</span></div>`).join('');
    $('source-title').textContent = analysis.source.title;
    const origin = analysis.source.origin === 'youtube_captions' ? `${analysis.source.auto_generated ? 'Automatic' : 'Manual'} YouTube captions` : analysis.source.origin === 'published_transcript' ? 'Published speech transcript · no timestamps' : 'Imported transcript';
    $('status').textContent = `${origin}. ${stats.nodes} entities, ${stats.edges} links.${stats.omitted_entities ? ' '+stats.omitted_entities+' candidates omitted by the entity limit.' : ''}`;
    ['export-json','export-csv','export-mermaid','search-button'].forEach(id => $(id).disabled = false);
    $('search-results').innerHTML = ''; $('entity-filter').value = ''; $('show-cooccurrence').checked = true;
    renderGraph(); renderTable();
    $('inspector').innerHTML = `<h3>Source evidence</h3><p class="minor">Select a node or link to inspect it.</p><span class="pill">${esc(analysis.source.language)}</span><p class="minor">${esc(origin)}</p><p class="minor">Relations are extraction candidates. Source text is the authority.</p>`;
  } catch (error) { $('status').textContent = error.message; $('status').classList.add('error'); }
  finally { $('generate').disabled = false; $('generate').textContent = 'Generate graph'; }
});
function renderGraph() {
  if (typeof cytoscape === 'undefined') throw new Error('Graph library failed to load. Reload the page.');
  if (cy) cy.destroy();
  $('graph').innerHTML = '';
  cy = cytoscape({container:$('graph'),elements:[...analysis.nodes.map(n => ({data:{...n,color:colors[n.type]}})),...analysis.edges.map(e => ({data:{...e,label:e.kind === 'dependency' ? `${e.polarity === 'negative' ? 'not ' : ''}${e.relation}${e.modality === 'modal' ? ' [modal]' : ''}` : ''}}))],
    style:[{selector:'node',style:{'background-color':'data(color)','label':'data(label)','font-size':11,'color':'#344258','text-valign':'bottom','text-margin-y':7,'width':'mapData(mentions,1,15,18,38)','height':'mapData(mentions,1,15,18,38)','border-width':2,'border-color':'#fff','text-max-width':95,'text-wrap':'wrap'}},
      {selector:'edge',style:{'width':1.2,'line-color':'#c1ccd9','curve-style':'bezier','opacity':.65}},
      {selector:'edge[kind="cooccurrence"]',style:{'line-style':'dashed','width':1,'line-color':'#cbd3dd'}},
      {selector:'edge[kind="dependency"]',style:{'line-color':'#667f9d','target-arrow-color':'#667f9d','target-arrow-shape':'triangle','label':'data(label)','font-size':9,'text-background-color':'#fff','text-background-opacity':.85,'text-background-padding':3}},
      {selector:':selected',style:{'border-color':'#172d49','border-width':3,'line-color':'#224978','target-arrow-color':'#224978','opacity':1}},
      {selector:'.dimmed',style:{'opacity':.12}},{selector:'.hidden',style:{'display':'none'}}],
    layout:{name:'cose',animate:false,randomize:false,nodeRepulsion:8500,idealEdgeLength:100,gravity:.22,padding:35,numIter:800},minZoom:.2,maxZoom:3,wheelSensitivity:.2});
  cy.on('tap','node',event => inspectNode(event.target.id()));
  cy.on('tap','edge',event => inspectEdge(event.target.id()));
  cy.on('tap',event => { if(event.target === cy) cy.elements().removeClass('dimmed'); });
}
function inspectNode(id) {
  const node = analysis.nodes.find(n => n.id === id);
  const edges = analysis.edges.filter(e => e.source === id || e.target === id);
  const sentences = analysis.sentences.filter(s => s.entities.includes(id));
  cy.elements().removeClass('dimmed'); cy.elements().not(cy.getElementById(id).closedNeighborhood()).addClass('dimmed');
  $('inspector').innerHTML = `<h3>${esc(node.label)}</h3><span class="pill">${esc(node.type)}</span><span class="pill">${node.mentions} mentions</span><p class="minor">${node.degree} neighbors · community ${node.community + 1}</p><h3 style="margin-top:20px">Connected entities</h3>${[...new Set(edges.map(e => label(e.source === id ? e.target : e.source)))].map(n=>`<span class="pill">${esc(n)}</span>`).join('')}<h3 style="margin-top:20px">Sentences</h3>${sentences.slice(0,12).map(citation).join('')}`;
}
function inspectEdge(id) {
  const edge = analysis.edges.find(e => e.id === id);
  cy.elements().removeClass('dimmed');
  $('inspector').innerHTML = `<h3>${esc(label(edge.source))}<br><span class="minor">${esc(edge.polarity === 'negative' ? 'not '+edge.relation : edge.relation)}</span><br>${esc(label(edge.target))}</h3><span class="pill">${esc(edge.kind)}</span>${edge.kind === 'dependency' ? `<span class="pill">${esc(edge.modality)}</span>` : ''}<p class="minor">${edge.kind === 'cooccurrence' ? 'Shared sentence context; this link does not establish a semantic relationship.' : 'Verb relation extracted from grammar. Review the full sentence for intent, conditions and scope.'}</p>${edge.evidence.map(citation).join('')}`;
}
$('fit').addEventListener('click',()=>cy?.fit(cy.elements(':visible'),35));
$('show-cooccurrence').addEventListener('change',()=> { if(cy) cy.edges('[kind="cooccurrence"]').toggleClass('hidden',!$('show-cooccurrence').checked); });
$('entity-filter').addEventListener('input',()=> { if(!cy)return;const term=$('entity-filter').value.toLowerCase();cy.elements().removeClass('dimmed');if(term){const matches=cy.nodes().filter(n=>n.data('label').toLowerCase().includes(term));cy.elements().not(matches.closedNeighborhood()).addClass('dimmed');} });
function renderTable() {
  if(!analysis)return;
  if(activeTab === 'transcript') $('table-content').innerHTML = `<div class="table-scroll">${analysis.sentences.map(s=>`<div class="transcript-line"><span>${s.sentence_id+1} · ${time(s.start)}</span>${esc(s.text)}</div>`).join('')}</div>`;
  else if(activeTab === 'entities') $('table-content').innerHTML = `<div class="table-scroll"><table><thead><tr><th>Entity</th><th>Type</th><th>Mentions</th><th>Neighbors</th></tr></thead><tbody>${analysis.nodes.map(n=>`<tr data-node="${esc(n.id)}"><td>${esc(n.label)}</td><td>${esc(n.type)}</td><td>${n.mentions}</td><td>${n.degree}</td></tr>`).join('')}</tbody></table></div>`;
  else $('table-content').innerHTML = `<div class="table-scroll"><table><thead><tr><th>Source</th><th>Relation</th><th>Target</th><th>Method</th><th>Evidence</th></tr></thead><tbody>${analysis.edges.map(e=>`<tr data-edge="${e.id}"><td>${esc(label(e.source))}</td><td>${esc((e.polarity==='negative'?'not ':'')+e.relation)}${e.modality==='modal'?' [modal]':''}</td><td>${esc(label(e.target))}</td><td>${e.kind === 'dependency' ? 'Parsed' : 'Co-occurrence'}</td><td>${e.evidence.length}</td></tr>`).join('')}</tbody></table></div>`;
  $('table-content').querySelectorAll('[data-edge]').forEach(row=>row.addEventListener('click',()=>inspectEdge(row.dataset.edge)));
  $('table-content').querySelectorAll('[data-node]').forEach(row=>row.addEventListener('click',()=>inspectNode(row.dataset.node)));
}
['relations','transcript','entities'].forEach(tab => $(`${tab}-tab`).addEventListener('click',()=> { activeTab=tab;['relations','transcript','entities'].forEach(t=>{$(`${t}-tab`).classList.toggle('active',t===tab);$(`${t}-tab`).setAttribute('aria-selected',String(t===tab));});renderTable(); }));
$('search-form').addEventListener('submit',async event=> {
  event.preventDefault(); if(!analysis)return;
  $('search-button').disabled=true; $('search-results').innerHTML='<p class="minor">Finding evidence…</p>';
  try {const result=await api('/api/query',{analysis_id:analysis.analysis_id,query:$('query').value});
    $('search-results').innerHTML=`<div class="result-column"><h3>Graph-assisted retrieval</h3><p class="minor">${result.seeds.length} seed entities · ${result.expanded.length} neighbors</p>${result.results.map(citation).join('') || '<p class="minor">No matching evidence.</p>'}</div><div class="result-column"><h3>Keyword baseline</h3><p class="minor">Sentence-level keyword matches</p>${result.baseline.map(citation).join('') || '<p class="minor">No keyword matches.</p>'}</div>`;
  }catch(error){$('search-results').innerHTML=`<p class="error">${esc(error.message)}</p>`;}finally{$('search-button').disabled=false;}
});
function download(name,content,type){const url=URL.createObjectURL(new Blob([content],{type}));const link=document.createElement('a');link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('export-json').addEventListener('click',()=>download('speech-graph.json',JSON.stringify(analysis,null,2),'application/json'));
const csvCell = value => {let s=String(value??'');if(/^[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
$('export-csv').addEventListener('click',()=> {const rows=[['source','relation','target','kind','polarity','modality','sentence','start_seconds','end_seconds']];analysis.edges.forEach(e=>e.evidence.forEach(s=>rows.push([label(e.source),e.relation,label(e.target),e.kind,e.polarity,e.modality,s.text,s.start,s.end])));download('speech-relations.csv',rows.map(row=>row.map(csvCell).join(',')).join('\r\n'),'text/csv');});
$('export-mermaid').addEventListener('click',()=> {const ids=new Map(analysis.nodes.map((n,i)=>[n.id,'n'+i]));const safe=s=>String(s).replace(/["<>\n\r|]/g,' ').replaceAll('&',' and ');const lines=['graph LR',...analysis.nodes.map(n=>`  ${ids.get(n.id)}["${safe(n.label)}"]`),...analysis.edges.map(e=>`  ${ids.get(e.source)} ${e.kind==='cooccurrence'?'-.':'--'} "${safe((e.polarity==='negative'?'not ':'')+e.relation+(e.modality==='modal'?' [modal]':''))}" ${e.kind==='cooccurrence'?'.->':'-->'} ${ids.get(e.target)}`)];download('speech-graph.mmd',lines.join('\n'),'text/plain');});
