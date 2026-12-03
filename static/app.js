const $ = id => document.getElementById(id);
let analysis = null, cy = null, activeTab = 'relations';
const colors = {Person:'#315b8c',Organization:'#398370',Place:'#b87832',Concept:'#7c68a2',Object:'#7c68a2',Event:'#7c68a2'};
const esc = text => String(text ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const label = id => analysis.nodes.find(n => n.id === id)?.label || id;
const time = seconds => seconds == null ? 'Untimed transcript' : `${Math.floor(seconds/60)}:${String(Math.floor(seconds%60)).padStart(2,'0')}`;
const isLlm = () => analysis?.method.generative_model;
const relationLabel = edge => `${edge.polarity === 'negative' ? 'not ' : ''}${edge.relation}${edge.modality !== 'asserted' ? ` [${edge.modality}]` : ''}`;
function citation(e) {
  const stamp = e.start == null ? `${isLlm() ? 'Passage' : 'Sentence'} ${e.sentence_id + 1} · untimed` : `${time(e.start)}–${time(e.end)} · caption cue`;
  const link = e.start != null && analysis.source.video_id ? ` <a target="_blank" rel="noreferrer" href="https://www.youtube.com/watch?v=${encodeURIComponent(analysis.source.video_id)}&t=${Math.floor(e.start)}">Play ↗</a>` : '';
  const explanation = e.explanation ? `<p class="relation-explanation"><strong>Why this edge?</strong> ${esc(e.explanation)}</p>` : '';
  return `<div class="evidence">${explanation}${esc(e.text)}<small>${stamp}${link}</small></div>`;
}
async function api(path, body, headers = {}) {
  const response = await fetch(path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', ...headers},
    body: JSON.stringify(body),
    redirect: 'error',
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Check the input and try again.');
  return result;
}
async function analyzeWithProgress(body, headers) {
  if (body.engine === 'baseline') return api('/api/analyze', body, headers);
  const {job_id} = await api('/api/jobs', body, headers);
  const started = Date.now();
  while (true) {
    await new Promise(resolve => setTimeout(resolve, 1500));
    const response = await fetch(`/api/jobs/${encodeURIComponent(job_id)}`, {redirect:'error'});
    if (!response.ok) throw new Error('Could not read analysis progress. Keep the app server running.');
    const job = await response.json();
    if (job.status === 'failed') throw new Error(job.error);
    if (job.status === 'complete') return job.result;
    const progress = job.progress;
    const elapsed = Math.floor((Date.now()-started)/1000);
    const stage = {reading:'Reading transcript',extracting:'Extracting relationships',reviewing:'Reviewing source evidence',assembling:'Assembling graph'}[progress.stage] || 'Processing';
    const chunk = progress.total_chunks ? ` · excerpt ${progress.chunk}/${progress.total_chunks}` : '';
    $('status').textContent = `${stage}${chunk} · ${Math.floor(elapsed/60)}m ${elapsed%60}s elapsed. Local 27B runs can take several minutes per excerpt.`;
  }
}
const sourceMode = () => $('source-mode').querySelector('input:checked').value;
function updateSource() {
  const mode = sourceMode();
  const selected = mode === 'published' ? 'demo' : mode;
  ['demo','youtube','text'].forEach(mode => $(`${mode}-input`).hidden = selected !== mode);
}
$('source-mode').addEventListener('change', updateSource);
updateSource();
function updateEngine() {
  const notes = {
    native: 'Uses the existing GGUF through llama.cpp. Start with a short excerpt; 27B extraction and review can take several minutes.',
    llm: 'Requires Ollama with the configured local model. Each relation is reviewed against a transcript quote.',
    gemini: 'Transcript excerpts are sent to Google for extraction and review.',
    baseline: 'Uses spaCy entities, grammatical relations and shared sentence context.',
  };
  const engine = $('engine').value;
  $('gemini-key-field').hidden = engine !== 'gemini';
  $('native-demo').hidden = engine !== 'native';
  $('method-note').textContent = notes[engine];
}
$('engine').addEventListener('change', updateEngine);
updateEngine();
if ($('engine').value === 'native') {
  fetch('/api/runtime').then(response => response.json()).then(runtime => {
    if (!analysis && !$('generate').disabled) $('status').textContent = runtime.message;
  }).catch(() => {});
}
$('file-input').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  if (file.size > 220000) { $('status').textContent = 'File too large. Import a shorter transcript.'; return; }
  $('transcript').value = await file.text();
  $('transcript-title').value = file.name.replace(/\.(txt|srt|vtt)$/i,'');
});
$('generate').addEventListener('click', async () => {
  const engine = $('engine').value;
  const headers = {};
  if (engine === 'gemini') {
    const key = $('gemini-key').value.trim();
    if (!key) {
      $('status').textContent = 'Enter your Gemini API key.';
      $('status').classList.add('error');
      $('gemini-key').focus();
      return;
    }
    headers['X-Gemini-API-Key'] = key;
  }
  $('generate').disabled = true; $('generate').textContent = 'Processing…';
  $('status').classList.remove('error');
  $('status').textContent = engine === 'baseline'
    ? 'Reading transcript and extracting entities…'
    : 'Extracting and reviewing relationships. Longer transcripts may take several minutes.';
  try {
    const result = await analyzeWithProgress({engine,mode:sourceMode(),url:$('video-url').value,text:$('transcript').value,title:$('transcript-title').value || 'Imported transcript',max_nodes:Number($('node-limit').value)}, headers);
    showAnalysis(result);
  } catch (error) { $('status').textContent = error.message; $('status').classList.add('error'); }
  finally { $('generate').disabled = false; $('generate').textContent = 'Generate graph'; }
});
function showAnalysis(result) {
    analysis = result;
    const stats = analysis.stats;
    const relationMetrics = isLlm() ? [[stats.llm_relations,'Reviewed relations']]
      : [[stats.dependency_relations,'Parsed relations'],[stats.cooccurrences,'Context links']];
    $('metrics').hidden = false;
    $('metrics').innerHTML = [[stats.nodes,'Entities'],...relationMetrics,[stats.sentences,isLlm() ? 'Passages' : 'Sentences'],[stats.processing_seconds+'s','Processing time']].map(([v,k]) => `<div class="metric"><strong>${v}</strong><span>${k}</span></div>`).join('');
    $('source-title').textContent = `${analysis.source.title} · ${analysis.method.engine}`;
    const origin = analysis.source.origin === 'youtube_captions' ? `${analysis.source.auto_generated ? 'Automatic' : 'Manual'} YouTube captions` : analysis.source.origin === 'published_transcript' ? 'Published speech transcript · no timestamps' : 'Imported transcript';
    const discarded = isLlm() && stats.rejected_relation_proposals
      ? ` ${stats.rejected_relation_proposals} of ${stats.relation_proposals} relation proposals rejected.` : '';
    const omitted = stats.omitted_entities ? ` ${stats.omitted_entities} entities omitted by the display limit.` : '';
    $('status').textContent = `${origin}. ${stats.nodes} entities, ${stats.edges} links.${discarded}${omitted}`;
    $('cooccurrence-control').hidden = isLlm();
    $('edge-legend').textContent = isLlm() ? 'Arrows show directed, model-reviewed relationships'
      : 'Solid links show parsed relations. Dashed links show co-occurrence.';
    ['export-json','export-csv','export-mermaid','search-button'].forEach(id => $(id).disabled = false);
    $('search-results').innerHTML = ''; $('entity-filter').value = ''; $('show-cooccurrence').checked = true;
    renderGraph(); renderTable();
    $('inspector').innerHTML = `<h3>Source evidence</h3><p class="minor">Select a node or link to inspect it.</p><span class="pill">${esc(analysis.source.language)}</span><p class="minor">${esc(origin)}</p>`;
}
$('native-demo').addEventListener('click', async () => {
  try {
    const response = await fetch('/api/demo/native');
    if (!response.ok) throw new Error('Could not load the verified native result.');
    const result = await response.json();
    $('source-mode').querySelector('input[value="text"]').checked = true;
    updateSource();
    $('transcript').value = result.source.segments.map(s => s.text).join('\n');
    $('transcript-title').value = result.source.title;
    $('status').classList.remove('error');
    showAnalysis(result);
    $('status').textContent = `Saved result from a real native Qwen run. ${result.stats.nodes} entities, ${result.stats.edges} reviewed relation. Original extraction + review: ${result.stats.processing_seconds}s. Generate graph runs the model again.`;
  } catch (error) { $('status').textContent = error.message; $('status').classList.add('error'); }
});
function renderGraph() {
  if (typeof cytoscape === 'undefined') throw new Error('Graph library failed to load. Reload the page.');
  if (cy) cy.destroy();
  cy = null;
  if (!analysis.nodes.length) {
    $('graph').innerHTML = '<div class="empty-state"><p>No entities found in this transcript.</p></div>';
    return;
  }
  $('graph').innerHTML = '';
  cy = cytoscape({container:$('graph'),elements:[...analysis.nodes.map(n => ({data:{...n,color:colors[n.type]}})),...analysis.edges.map(e => ({data:{...e,label:e.kind === 'cooccurrence' ? '' : relationLabel(e)}}))],
    style:[{selector:'node',style:{'background-color':'data(color)','label':'data(label)','font-size':11,'color':'#344258','text-valign':'bottom','text-margin-y':7,'width':'mapData(mentions,1,15,18,38)','height':'mapData(mentions,1,15,18,38)','border-width':2,'border-color':'#fff','text-max-width':95,'text-wrap':'wrap'}},
      {selector:'edge',style:{'width':1.2,'line-color':'#c1ccd9','curve-style':'bezier','opacity':.65}},
      {selector:'edge[kind="cooccurrence"]',style:{'line-style':'dashed','width':1,'line-color':'#cbd3dd'}},
      {selector:'edge[kind="dependency"], edge[kind="llm"]',style:{'line-color':'#667f9d','target-arrow-color':'#667f9d','target-arrow-shape':'triangle','label':'data(label)','font-size':9,'text-background-color':'#fff','text-background-opacity':.85,'text-background-padding':3}},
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
  $('inspector').innerHTML = `<h3>${esc(node.label)}</h3><span class="pill">${esc(node.type)}</span><span class="pill">${node.mentions} mentions</span><p class="minor">${node.degree} neighbors · community ${node.community + 1}</p><h3 style="margin-top:20px">Connected entities</h3>${[...new Set(edges.map(e => label(e.source === id ? e.target : e.source)))].map(n=>`<span class="pill">${esc(n)}</span>`).join('')}<h3 style="margin-top:20px">${isLlm() ? 'Transcript passages' : 'Sentences'}</h3>${sentences.slice(0,12).map(citation).join('')}`;
}
function inspectEdge(id) {
  const edge = analysis.edges.find(e => e.id === id);
  cy.elements().removeClass('dimmed');
  const method = edge.kind === 'llm' ? 'Model-reviewed' : edge.kind === 'dependency' ? 'Parsed' : 'Co-occurrence';
  const category = edge.category ? `<span class="pill">${esc(edge.category)}</span>` : '';
  const scope = edge.kind !== 'cooccurrence' ? `<span class="pill">${esc(edge.polarity)} · ${esc(edge.modality)}</span>` : '';
  $('inspector').innerHTML = `<h3>${esc(label(edge.source))}<br><span class="minor">${esc(relationLabel(edge))}</span><br>${esc(label(edge.target))}</h3><span class="pill">${method}</span>${category}${scope}${edge.evidence.map(citation).join('')}`;
}
$('fit').addEventListener('click',()=>cy?.fit(cy.elements(':visible'),35));
$('show-cooccurrence').addEventListener('change',()=> { if(cy) cy.edges('[kind="cooccurrence"]').toggleClass('hidden',!$('show-cooccurrence').checked); });
$('entity-filter').addEventListener('input',()=> { if(!cy)return;const term=$('entity-filter').value.toLowerCase();cy.elements().removeClass('dimmed');if(term){const matches=cy.nodes().filter(n=>n.data('label').toLowerCase().includes(term));cy.elements().not(matches.closedNeighborhood()).addClass('dimmed');} });
function renderTable() {
  if(!analysis)return;
  if(activeTab === 'transcript') $('table-content').innerHTML = `<div class="table-scroll">${analysis.sentences.map(s=>`<div class="transcript-line"><span>${s.sentence_id+1} · ${time(s.start)}</span>${esc(s.text)}</div>`).join('')}</div>`;
  else if(activeTab === 'entities') $('table-content').innerHTML = `<div class="table-scroll"><table><thead><tr><th>Entity</th><th>Type</th><th>Mentions</th><th>Neighbors</th></tr></thead><tbody>${analysis.nodes.map(n=>`<tr data-node="${esc(n.id)}"><td>${esc(n.label)}</td><td>${esc(n.type)}</td><td>${n.mentions}</td><td>${n.degree}</td></tr>`).join('')}</tbody></table></div>`;
  else if (!analysis.edges.length) $('table-content').innerHTML = '<p class="minor">No relationships were found in this transcript.</p>';
  else $('table-content').innerHTML = `<div class="table-scroll"><table><thead><tr><th>Source</th><th>Relation</th><th>Target</th><th>${isLlm() ? 'Category' : 'Method'}</th><th>Evidence</th></tr></thead><tbody>${analysis.edges.map(e=>`<tr data-edge="${e.id}"><td>${esc(label(e.source))}</td><td>${esc(relationLabel(e))}</td><td>${esc(label(e.target))}</td><td>${esc(e.category || (e.kind === 'dependency' ? 'Parsed' : 'Co-occurrence'))}</td><td><button type="button" aria-label="Inspect ${esc(label(e.source))} to ${esc(label(e.target))}">${e.evidence.length} ${e.evidence.length === 1 ? 'passage' : 'passages'}</button></td></tr>`).join('')}</tbody></table></div>`;
  $('table-content').querySelectorAll('[data-edge]').forEach(row=>row.addEventListener('click',()=> {
    inspectEdge(row.dataset.edge);
    $('inspector').focus();
  }));
  $('table-content').querySelectorAll('[data-node]').forEach(row=>row.addEventListener('click',()=>inspectNode(row.dataset.node)));
}
['relations','transcript','entities'].forEach(tab => $(`${tab}-tab`).addEventListener('click',()=> { activeTab=tab;['relations','transcript','entities'].forEach(t=>{$(`${t}-tab`).classList.toggle('active',t===tab);$(`${t}-tab`).setAttribute('aria-selected',String(t===tab));});renderTable(); }));
$('search-form').addEventListener('submit',async event=> {
  event.preventDefault(); if(!analysis)return;
  $('search-button').disabled=true; $('search-results').innerHTML='<p class="minor">Finding evidence…</p>';
  try {const result=await api('/api/query',{analysis_id:analysis.analysis_id,query:$('query').value});
    $('search-results').innerHTML=`<div class="result-column"><h3>Graph-assisted retrieval</h3><p class="minor">${result.seeds.length} seed entities · ${result.expanded.length} neighbors</p>${result.results.map(citation).join('') || '<p class="minor">No matching evidence.</p>'}</div><div class="result-column"><h3>Keyword baseline</h3><p class="minor">Transcript keyword matches</p>${result.baseline.map(citation).join('') || '<p class="minor">No keyword matches.</p>'}</div>`;
  }catch(error){$('search-results').innerHTML=`<p class="error">${esc(error.message)}</p>`;}finally{$('search-button').disabled=false;}
});
function download(name,content,type){const url=URL.createObjectURL(new Blob([content],{type}));const link=document.createElement('a');link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('export-json').addEventListener('click',()=>download('speech-graph.json',JSON.stringify(analysis,null,2),'application/json'));
const csvCell = value => {let s=String(value??'');if(/^[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
$('export-csv').addEventListener('click',()=> {const rows=[['source','relation','target','kind','polarity','modality','sentence','start_seconds','end_seconds','category','explanation']];analysis.edges.forEach(e=>e.evidence.forEach(s=>rows.push([label(e.source),e.relation,label(e.target),e.kind,e.polarity,e.modality,s.text,s.start,s.end,e.category,s.explanation])));download('speech-relations.csv',rows.map(row=>row.map(csvCell).join(',')).join('\r\n'),'text/csv');});
$('export-mermaid').addEventListener('click',()=> {const ids=new Map(analysis.nodes.map((n,i)=>[n.id,'n'+i]));const safe=s=>String(s).replace(/["<>\n\r|]/g,' ').replaceAll('&',' and ');const lines=['graph LR',...analysis.nodes.map(n=>`  ${ids.get(n.id)}["${safe(n.label)}"]`),...analysis.edges.map(e=>`  ${ids.get(e.source)} ${e.kind==='cooccurrence'?'-.':'--'} "${safe(relationLabel(e))}" ${e.kind==='cooccurrence'?'.->':'-->'} ${ids.get(e.target)}`)];download('speech-graph.mmd',lines.join('\n'),'text/plain');});
