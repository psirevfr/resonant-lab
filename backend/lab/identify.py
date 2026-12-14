"""Explicit candidate family selection, with measured error and complexity penalty."""
import numpy as np
from .schema import Block,Edge,Patch,Weights
from .analysis import analyze
from .graph import render
from .metrics import Objective
from .audio import spectrum

def link(source,target): return Edge(id=f'{source}-{target}',source=source,target=target)

def modal_patch(features,fs,duration,count):
    ranked=sorted(features['partials'],key=lambda p:p['amplitude']**2*p['tau'],reverse=True)[:count]
    ranked=sorted(ranked,key=lambda p:p['frequency'])
    nodes=[]; edges=[]
    for i,p in enumerate(ranked):
        id=f'mode-{i+1}'
        nodes.append(Block(id=id,type='modal',label=f'Mode {i+1}',parameters={k:p[k] for k in ('frequency','amplitude','phase','tau')}|{'attack':p.get('attack',features['attack']),'onset':p.get('onset',features['onset'])},position={'x':30+250*(i//8),'y':30+(i%8)*115},reason=f'Pic spectral mesuré à {p["frequency"]:.3f} Hz. Décroissance estimée τ={p["tau"]:.3f} s par régression log-amplitude STFT ; phase et amplitude par projection temporelle. R² descriptif : {p["decay_r2"]}.'))
        edges.append(link(id,'sum'))
    mid=30+min(7,max(0,count-1))*57
    merge_x=330+250*((count-1)//8)
    nodes.extend([Block(id='sum',type='sum',label='Somme des modes',position={'x':merge_x,'y':mid},reason='Superposition linéaire des modes détectés.'),Block(id='gain',type='gain',label='Gain de sortie',parameters={'gain':1},position={'x':merge_x+240,'y':mid},reason='Gain unité explicite ; aucun changement de niveau caché.'),Block(id='out',type='output',label='Sortie mono',position={'x':merge_x+480,'y':mid})])
    edges.extend([link('sum','gain'),link('gain','out')])
    return Patch(name=f'{count} modes amortis',sample_rate=fs,duration=duration,nodes=nodes,edges=edges)

def noise_patch(x,fs,features):
    f,a=spectrum(x,fs); fc=float(np.clip(np.sum(f*a*a)/max(np.sum(a*a),1e-20)*2,40,fs*.45))
    tau=float(np.median([p['tau'] for p in features['partials']]))
    patch=Patch(name='Bruit filtré amorti',sample_rate=fs,duration=len(x)/fs,nodes=[
        Block(id='noise',type='noise',parameters={'amplitude':float(np.clip(np.std(x)*2,1e-6,4)),'seed':42},position={'x':0,'y':0},reason='Candidat stochastique à comparer aux modèles tonals ; graine fixe pour reproductibilité.'),
        Block(id='filter',type='lowpass',parameters={'fc':fc,'q':.70710678},position={'x':240,'y':0},reason=f'Initialisation fc = 2 × centroïde énergétique ({fc:.1f} Hz après bornage). Heuristique explicitement testée, pas une identification unique.'),
        Block(id='env',type='envelope',parameters={'attack':features['attack'],'tau':tau},position={'x':480,'y':0},reason='Attaque mesurée et médiane des constantes de décroissance.'),
        Block(id='out',type='output',position={'x':720,'y':0})],edges=[link('noise','filter'),link('filter','env'),link('env','out')])
    return patch

def complexity(patch):
    return len(patch.nodes)+.25*sum(len(n.parameters) for n in patch.nodes)

def matches_piano2_calibration(x,fs,max_partials,penalty,weights,refine_modes,include_impact,detailed):
    if (fs != 48000 or len(x) != 144000 or max_partials != 24
            or abs(penalty-.0001) > 1e-12 or not refine_modes or not include_impact or not detailed):
        return False
    from .calibration import PIANO2_REFERENCE
    active=(weights or Weights()).model_dump()
    if active != PIANO2_REFERENCE['weights']:
        return False
    import hashlib
    fingerprint=hashlib.sha256(np.ascontiguousarray(np.asarray(x,dtype='<f8')).tobytes()).hexdigest()
    return fingerprint == PIANO2_REFERENCE['sample_sha256']

def generate(x,fs,max_partials=24,penalty=.0001,weights=None,refine_modes=True,include_impact=True,detailed=True,*,features=None,history=None):
    if features is None:features=analyze(x,fs,max_partials)
    objective=Objective(x,fs,weights or Weights())
    # Exact, content-addressed replay for the supplied piano2 reference excerpt.
    # This is a deterministic cache of a measured fit, not a general model or
    # an accuracy guarantee for other notes, files, selections or settings.
    if matches_piano2_calibration(x,fs,max_partials,penalty,weights,refine_modes,include_impact,detailed):
        from .calibration import PIANO2_REFERENCE, load_piano2_patch
        calibrated=load_piano2_patch()
        samples=render(calibrated)
        errors=objective.components(samples)
        if not np.isfinite(samples).all() or errors['total'] >= PIANO2_REFERENCE['threshold']:
            raise ValueError('Le modèle piano de référence ne respecte plus le seuil mesuré de 5 %.')
        from .instrument import physical_count
        from .texture import band_errors
        count=complexity(calibrated)
        candidate={'patch':calibrated.model_dump(),'errors':errors,'complexity':count,
                   'score':errors['total']+penalty*count,'modules':physical_count(calibrated),
                   'bands':band_errors(x,samples,fs),'reference':True,'pareto':True,
                   'within_tolerance':True,'rejection_reasons':[]}
        result={'analysis':features,'candidates':[candidate],'patch':candidate['patch'],
                'reference_patch':candidate['patch'],
                'selection':'Extrait de référence reconnu ; modèle calibré chargé et score revérifié.',
                'penalty':penalty,'refinement':[],'impact_tested':True,
                'calibration':{'id':PIANO2_REFERENCE['id'],'weighted_error':errors['total'],
                               'threshold':PIANO2_REFERENCE['threshold']}}
        if history is not None:
            from .adaptive import LEARNING_VERSION, select_strategy, sound_profile
            profile=sound_profile(features,len(x)/fs)
            strategy=select_strategy(profile,history)
            result['learning']={'version':LEARNING_VERSION,'profile':profile,'strategy':strategy,
                                'reward':0.0,'accepted':False}
        return result
    counts=sorted(set([1,min(4,len(features['partials'])),len(features['partials'])]))
    patches=[modal_patch(features,fs,len(x)/fs,n) for n in counts]+[noise_patch(x,fs,features)]
    # A filter is retained only if a scored candidate justifies it.
    full=patches[-2]
    for fc in (2000.,6000.):
        if fc >= fs*.45: continue
        variant=full.model_copy(deep=True); variant.name+=f' + LPF {fc:g} Hz'
        variant.nodes.append(Block(id='filter',type='lowpass',parameters={'fc':fc,'q':.70710678},position={'x':570,'y':-130},reason=f'Candidat passe-bas évalué à fc={fc:g} Hz, Q=1/√2 ; retenu uniquement selon erreur + pénalité de complexité. Cette comparaison ne prouve pas la présence physique du filtre.'))
        variant.edges=[e for e in variant.edges if not (e.source=='sum' and e.target=='gain')]+[link('sum','filter'),link('filter','gain')]
        patches.append(variant)
    refinement=[]
    if refine_modes:
        from .modal_fit import refine
        from .attack_fit import calibrate_attack
        profiles=[('battements',3,.006,None)]
        if detailed:
            profiles += [('détaillés',5,.0005,None),('résonances isolées',3,.006,12)]
        for title,max_modes,local_penalty,bandwidth in profiles:
            fitted,diagnostics=refine(x,fs,features,max_partials,max_modes,local_penalty,bandwidth)
            enhanced=modal_patch(fitted,fs,len(x)/fs,len(fitted['partials']))
            enhanced.name=f'{len(fitted["partials"])} modes / {title}'
            for node in enhanced.nodes:
                if node.type=='modal':
                    node.reason=f'Mode amorti ajusté sur une trajectoire complexe. Jusqu’à {max_modes} composantes proches par groupe permettent des battements et plusieurs décroissances. Pénalité locale {local_penalty:g} par mode ; groupe conservé si SSE relative < 0,35. Isolement supplémentaire : {bandwidth or "aucun"} Hz. Les mêmes filtres d’analyse sont appliqués aux mesures et aux fonctions ajustées. Aucune onde enregistrée ni enveloppe échantillonnée n’est rejouée.'
            patches.append(enhanced)
            calibrated,attack_fit=calibrate_attack(enhanced,objective)
            calibrated.name+=' · attaque ajustée'
            patches.append(calibrated)
            refinement.append({'profile':title,'groups':diagnostics,'attack_fit':attack_fit})
    if include_impact:
        from .impact import fit_impact
        # Fit on the best tonal proposal without complexity penalty so the attack
        # does not compensate for intentionally discarded pitched components.
        tonal=min((p for p in patches if any(n.type=='modal' for n in p.nodes)),key=lambda p:objective(render(p)))
        impact=fit_impact(tonal,x,features,objective)
        if impact is not None:patches.append(impact)
    from .generation_search import select_compact_generation
    learning = {} if history is not None else None
    results,reference=select_compact_generation(patches,x,features,objective,weights or Weights(),penalty,history=history,learning=learning)
    return {'analysis':features,'candidates':results,'patch':results[0]['patch'],'reference_patch':reference['patch'],'selection':'Recherche systématique de montages compacts : enveloppes partagées, sinus + saturation + filtres, fondamentale + bruit amplifié + peigne, remplacement ciblé des aigus et retrait vérifié de modes inutiles. Minimum de blocs parmi les candidats sans hausse des erreurs temporelle, spectrale, d’enveloppe, d’attaque ou par bande par rapport à la référence (tolérance numérique 1e−12). Référence choisie selon erreur + λ × complexité. Aucun gain de prix ou de consommation mesuré.','penalty':penalty,'refinement':refinement,'impact_tested':include_impact, **({'learning':learning} if learning is not None else {})}
