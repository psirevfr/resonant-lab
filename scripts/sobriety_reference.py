"""Synthetic native fixtures for validate_sobriety_wasm.mjs; needs test dependencies."""
import json,runpy
from pathlib import Path
from lab.compute import compute
from lab.graph import render
from lab.schema import Patch,Block
from lab.identify import link
root=Path(__file__).resolve().parents[1]
fixtures=runpy.run_path(str(root/'backend/tests/test_sobriety.py'))
p,x=fixtures['nonlinear_fixture']()
reference={}
for name in ('nonlinear-bank','reloaded-shared'):
    request={'audio_id':'synthetic','patch':p.model_dump(),'tolerance':.2,'test_shaping':name=='nonlinear-bank','test_noise':False,'protect_texture':True}
    r=compute('compact',request,x,p.sample_rate)
    q=Patch.model_validate(r['patch'])
    reference[name]={'request':request,'input':x.tolist(),'fs':p.sample_rate,'output':render(q).tolist(),'error':r['final'],'types':[n.type for n in q.nodes]}
    p=q;x=render(q)
fs=48000
mixed=Patch(sample_rate=fs,duration=.18,nodes=[
    Block(id='early',type='modal',parameters={'frequency':440,'amplitude':.24,'phase':.31,'tau':.3,'attack':.001,'onset':.004}),
    Block(id='late',type='modal',parameters={'frequency':659.3,'amplitude':.12,'phase':-1.1,'tau':.17,'attack':.014,'onset':.013}),
    Block(id='sum',type='sum'),Block(id='out',type='output')],
    edges=[link('early','sum'),link('late','sum'),link('sum','out')])
mx=render(mixed)
request={'audio_id':'synthetic-mixed','patch':mixed.model_dump(),'tolerance':0,'test_shaping':False,'test_noise':False}
r=compute('compact',request,mx,fs);q=Patch.model_validate(r['patch'])
reference['mixed-attack-onset']={'request':request,'input':mx.tolist(),'fs':fs,'output':render(q).tolist(),'error':r['final'],'types':[n.type for n in q.nodes]}
(root/'.local/sobriety-wasm-reference.json').write_text(json.dumps(reference,allow_nan=False))
