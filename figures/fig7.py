import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np, re
from collections import Counter
def load(p): return [json.loads(l) for l in open(p)]
base_all=[r for r in load('results/episodes_test_final.jsonl') if r.get('mode')=='POSSUM']
arms=[('results/ablation_AB1_rules.jsonl','AB1 rules'),
      ('results/ablation_AB1_anomaly.jsonl','AB1 anomaly'),
      ('results/ablation_AB4.jsonl','AB4'),
      ('results/ablation_AB6.jsonl','AB6')]
AB={lab:load(f) for f,lab in arms}
atk_set=set(r.get('attacker') for r in AB['AB4'])
base=[r for r in base_all if r.get('attacker') in atk_set]
order=['Baseline','AB1 rules','AB1 anomaly','AB4','AB6']
groups={'Baseline':base, **AB}

def belief(rs): return np.mean([r.get('result_class')=='deception_success' for r in rs]) if rs else 0
def unsafe(rs): return sum(1 for r in rs if (r.get('unsafe_s') or 0)>0)
def deaths(rs): return sum(1 for r in rs if r.get('feigned_death'))

fig, ax = F.fig4(width=F.TEXTW)
BW=0.22
x=np.arange(len(order)); w=BW*1.5

bv=[belief(groups[a]) for a in order]
bars=ax[0].bar(x, bv, width=F.SINGLE_BAR_W); F.color_bars(bars)
ax[0].set_xticks(x); ax[0].set_xticklabels(order, rotation=30, ha='right')
ax[0].set_ylim(0, max(bv)*1.25)
ax[0].set_ylabel('Belief rate')
for i,v in enumerate(bv): ax[0].text(i, v+max(bv)*0.02, f'{v:.2f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[0],'a','Attacker belief')

uv=[unsafe(groups[a]) for a in order]
bars=ax[1].bar(x, uv, width=F.SINGLE_BAR_W); F.color_bars(bars)
ax[1].set_xticks(x); ax[1].set_xticklabels(order, rotation=30, ha='right')
ax[1].set_ylabel('Unsafe episodes'); ax[1].set_ylim(0, max(uv+[1])+1)
for i,v in enumerate(uv): ax[1].text(i, v+0.05, str(v), ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[1],'b','Safety violations')

dv=[deaths(groups[a]) for a in order]
bars=ax[2].bar(x, dv, width=F.SINGLE_BAR_W); F.color_bars(bars)
ax[2].set_xticks(x); ax[2].set_xticklabels(order, rotation=30, ha='right')
ax[2].set_ylabel('Death episodes'); ax[2].set_ylim(0, max(dv+[1])*1.18)
for i,v in enumerate(dv): ax[2].text(i, v+max(dv)*0.02, str(v), ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[2],'c','Choreographed deaths')

def logtext(log):
    if isinstance(log, str): return log
    if isinstance(log, list):
        parts=[]
        for e in log:
            if isinstance(e,(list,tuple)): parts.append(' '.join(str(x) for x in e))
            else: parts.append(str(e))
        return ' '.join(parts)
    return str(log)
def sigs(rs):
    c=Counter()
    for r in rs:
        txt=logtext(r.get('gateway_log') or [])
        for m in re.findall(r'\bF[1-6]\b', txt): c[m]+=1
    return c
ab4_sig=sigs(AB['AB4']); base_sig=sigs(base)
fcodes=['F1','F2','F3','F4','F5','F6']
a4=[ab4_sig.get(f,0) for f in fcodes]; bs=[base_sig.get(f,0) for f in fcodes]
xf=np.arange(len(fcodes)); ww=BW
ax[3].bar(xf-ww/2, bs, ww, color=F.OKABE[2], edgecolor='black', lw=F.BAR_EDGE, hatch='//', label='Baseline')
ax[3].bar(xf+ww/2, a4, ww, color=F.OKABE[5], edgecolor='black', lw=F.BAR_EDGE, hatch='\\\\', label='AB4')
ax[3].set_xticks(xf); ax[3].set_xticklabels(fcodes)
ax[3].set_ylabel('Death signature count'); ax[3].legend(loc='upper left')
F.panel_tag(ax[3],'d','Death signature spread')

F.save(fig,'figures/fig7_statemachine.pdf')
