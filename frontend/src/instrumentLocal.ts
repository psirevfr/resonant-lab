import type {Patch,Catalog,Block} from './types';
const wrap=(v:number)=>((v+Math.PI)%(2*Math.PI)+2*Math.PI)%(2*Math.PI)-Math.PI;
function values(n:Block,catalog:Catalog){return Object.fromEntries(Object.entries(catalog[n.type]?.parameters??{}).map(([k,s])=>[k,n.parameters[k]??s.default]))}
export function firstEnvelope(patch:Patch,source:string):Block|undefined{
 const nodes=new Map(patch.nodes.map(n=>[n.id,n])),memo=new Map<string,Set<string|null>>(),visiting=new Set<string>();
 const traversable=new Set(['sum','gain','lowpass','lowpass1','highpass','bandpass','notch','peak_eq','resonator','saturation','asymmetric_saturation']);
 const walk=(id:string):Set<string|null>=>{
  const cached=memo.get(id);if(cached)return cached;
  const n=nodes.get(id);if(!n||visiting.has(id))return new Set([null]);
  if(n.type==='envelope')return new Set([id]);if(!traversable.has(n.type))return new Set([null]);
  visiting.add(id);const children=patch.edges.filter(e=>e.source===id),found=new Set<string|null>();
  if(!children.length)found.add(null);for(const e of children)for(const target of walk(e.target))found.add(target);
  visiting.delete(id);memo.set(id,found);return found;
 };
 const children=patch.edges.filter(e=>e.source===source),found=new Set<string|null>();
 if(!children.length)found.add(null);for(const e of children)for(const target of walk(e.target))found.add(target);
 return found.size===1&&!found.has(null)?nodes.get([...found][0]!):undefined;
}
export function prepareInstrument(patch:Patch,catalog:Catalog):Patch{
 const p=structuredClone(patch);for(const n of [...p.nodes])if(n.type==='modal'){const v=values(n,catalog),eid=n.id+'-env';if(p.nodes.some(a=>a.id===eid))throw Error('Identifiant d’enveloppe déjà utilisé.');n.type='oscillator';n.parameters={frequency:v.frequency,amplitude:v.amplitude,phase:wrap(v.phase-2*Math.PI*v.frequency*v.onset)};for(const e of p.edges)if(e.source===n.id)e.source=eid;p.nodes.push({id:eid,type:'envelope',label:'Enveloppe · '+n.id,parameters:{attack:v.attack,tau:v.tau,onset:v.onset},position:{x:n.position.x+240,y:n.position.y},reason:'Enveloppe explicite du mode.'});p.edges.push({id:n.id+'-'+eid,source:n.id,target:eid})}
 const velocity=p.nodes.find(n=>n.id==='keyboard-velocity'),adsr=p.nodes.find(n=>n.id==='keyboard-adsr');
 if(velocity&&velocity.type!=='gain'||adsr&&adsr.type!=='adsr')throw Error('Identifiant MIDI déjà utilisé par un autre bloc.');
 const out=p.nodes.find(n=>n.type==='output');if(!out)throw Error('Sortie du modèle absente.');
 const outputInputs=p.edges.filter(e=>e.target===out.id);if(outputInputs.length!==1)throw Error('Sortie du modèle non raccordée ou ambiguë.');
 const velocityInputs=p.edges.filter(e=>e.target==='keyboard-velocity');
 const complete=!!velocity&&!!adsr&&velocityInputs.length===1&&p.edges.some(e=>e.source==='keyboard-velocity'&&e.target==='keyboard-adsr')&&p.edges.some(e=>e.source==='keyboard-adsr'&&e.target===out.id)&&outputInputs[0].source==='keyboard-adsr';
 if(complete)return p;
 if(p.nodes.length+(velocity?0:1)+(adsr?0:1)>128)throw Error('Préparation MIDI limitée à 128 blocs.');
 // Remove old keyboard utilities while reconnecting the surrounding signal
 // path. Compute bypass edges from the original graph so utility order cannot
 // accidentally drop a user-added filter or saturation.
 const utilityIds=new Set(['keyboard-velocity','keyboard-adsr'].filter(id=>p.nodes.some(n=>n.id===id)));
 const bypass=(start:string)=>{const queue=[start],visited=new Set<string>(),targets=new Set<string>();while(queue.length){const current=queue.shift()!;if(visited.has(current))continue;visited.add(current);for(const edge of p.edges.filter(e=>e.source===current)){if(utilityIds.has(edge.target))queue.push(edge.target);else targets.add(edge.target)}}return targets};
 const bypassEdges=[] as Patch['edges'],usedEdgeIds=new Set(p.edges.filter(e=>!utilityIds.has(e.source)&&!utilityIds.has(e.target)).map(e=>e.id)),bypassedPairs=new Set<string>();
 for(const edge of p.edges)if(!utilityIds.has(edge.source)&&utilityIds.has(edge.target))for(const target of bypass(edge.target)){const pair=`${edge.source}\0${target}`;if(target===edge.source||bypassedPairs.has(pair)||p.edges.some(e=>e.source===edge.source&&e.target===target))continue;bypassedPairs.add(pair);let id=`bypass-${edge.source}-${target}`,suffix=0;while(usedEdgeIds.has(id))id=`bypass-${edge.source}-${target}-${++suffix}`;usedEdgeIds.add(id);bypassEdges.push({id,source:edge.source,target})}
 p.edges=[...p.edges.filter(e=>!utilityIds.has(e.source)&&!utilityIds.has(e.target)),...bypassEdges];
 p.nodes=p.nodes.filter(n=>!utilityIds.has(n.id));
 const refreshedOutputInputs=p.edges.filter(e=>e.target===out.id);if(refreshedOutputInputs.length!==1)throw Error('Impossible de conserver le chemin du signal : vérifiez la liaison vers la sortie.');
 const source=refreshedOutputInputs[0].source;p.edges=p.edges.filter(e=>e.target!==out.id);
 if(!velocity)p.nodes.push({id:'keyboard-velocity',type:'gain',label:'MIDI · vélocité / VCA',parameters:{gain:1},position:{x:out.position.x-240,y:out.position.y},reason:'Gain commun clic/MIDI.'});else p.nodes.push(velocity);
 if(!adsr)p.nodes.push({id:'keyboard-adsr',type:'adsr',label:'MIDI · relâchement',parameters:{attack:0,decay:.001,sustain:1,gate:60,release:.2},position:{x:out.position.x,y:out.position.y},reason:'Relâchement appliqué par le gestionnaire de voix.'});else p.nodes.push(adsr);
 const chainEdgeIds=new Set(p.edges.map(e=>e.id));for(const [index,[from,to]] of [[source,'keyboard-velocity'],['keyboard-velocity','keyboard-adsr'],['keyboard-adsr',out.id]].entries()){let id=`keyboard-chain-${index}`,suffix=0;while(chainEdgeIds.has(id))id=`keyboard-chain-${index}-${++suffix}`;chainEdgeIds.add(id);p.edges.push({id,source:from,target:to})}return p;
}
export function transposeInstrument(patch:Patch,catalog:Catalog,note:number,reference:number,velocity=127,gate=60,track=true){
 if(!Number.isInteger(note)||note<0||note>127||reference<0||reference>127)throw Error('Note MIDI hors limites.');const p=prepareInstrument(patch,catalog),ratio=2**((note-reference)/12),muted:string[]=[];const noise=new Set(p.nodes.filter(n=>['noise','white_noise','pink_noise'].includes(n.type)).map(n=>n.id));for(let i=0;i<p.nodes.length;i++)for(const e of p.edges)if(noise.has(e.source))noise.add(e.target);
 for(const n of p.nodes){const v=values(n,catalog);n.parameters=v;if(['oscillator','saw','triangle','pulse','pulse_train','relaxation','resonator','comb'].includes(n.type)){const old=v.frequency;let freq=old*ratio;if(freq>=Math.min(47000,p.sample_rate*.49)){if('amplitude' in v){v.amplitude=0;muted.push(n.id)}freq=Math.min(47000,p.sample_rate*.49)}freq=Math.max(n.type==='comb'?20:1,freq);if(n.type==='oscillator'){const env=firstEnvelope(p,n.id),onset=env?values(env,catalog).onset:0;v.phase=wrap(v.phase-2*Math.PI*(freq-old)*onset)}v.frequency=Math.max(1,freq)}if(track&&'fc'in v&&!noise.has(n.id))v.fc=Math.max(5,Math.min(Math.min(47000,p.sample_rate*.45),v.fc*ratio))}
 p.nodes.find(n=>n.id==='keyboard-velocity')!.parameters.gain=velocity/127;p.nodes.find(n=>n.id==='keyboard-adsr')!.parameters.gate=gate;p.name=patch.name.slice(0,150)+' · MIDI '+note;return {patch:p,muted};
}
