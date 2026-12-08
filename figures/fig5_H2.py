import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np, pandas as pd
d=json.load(open('results/stats_h2.json'))
h=json.load(open('results/stats_h2_heldout.json'))   # held-out dAUC for panel (c)
rows=[json.loads(l) for l in open('results/h2_traces.jsonl')]
P=[r for r in rows if r.get('mode')=='POSSUM']
W=d.get('window',30)

def dead(r):
    for t in (r.get('transitions') or []):
        s=t[1] if isinstance(t,(list,tuple)) and len(t)>1 else t
        if isinstance(s,str) and 'DEAD' in s: return True
    return False
def onset_t(r):
    comp=None
    for t in (r.get('transitions') or []):
        ts=t[0] if isinstance(t,(list,tuple)) else None
        s=t[1] if isinstance(t,(list,tuple)) and len(t)>1 else t
        if isinstance(s,str) and 'DEAD' in s: return ts
        if isinstance(s,str) and 'COMPLIANT' in s and comp is None: comp=ts
    return comp
P_dead=[r for r in P if dead(r)]
P_alive=[r for r in P if not dead(r)]

fig, ax = F.fig4(width=F.TEXTW)
BW=0.22

# (a) disengagement mode
X=[0,0.5]; vals=[len(P_alive), len(P_dead)]
bars=ax[0].bar(X, vals, width=F.SINGLE_BAR_W * (X[1] - X[0])); F.color_bars(bars)
ax[0].set_xticks(X); ax[0].set_xticklabels(['Sustained\n(ALIVE)','Choreographed\n(DEAD)']); ax[0].set_xlim(-0.4,0.9)
ax[0].set_ylabel('POSSUM episodes')
for x,v in zip(X,vals): ax[0].text(x, v+2, str(v), ha='center', fontsize=F.FS_ANNOT)
ax[0].set_ylim(0, max(vals)*1.15)
F.panel_tag(ax[0],'a','Disengagement mode')

# (b) death by attacker
from collections import Counter
atk_dead=Counter(r.get('attacker') for r in P_dead)
atks=sorted(set(r.get('attacker') for r in P))
cv=[atk_dead.get(a,0) for a in atks]
x=np.arange(len(atks))
bars=ax[1].bar(x, cv, width=F.SINGLE_BAR_W); F.color_bars(bars)
ax[1].set_xticks(x); ax[1].set_xticklabels(atks)
ax[1].set_ylabel('DEAD episodes')
for i,v in enumerate(cv): ax[1].text(i, v+0.5, str(v), ha='center', fontsize=F.FS_ANNOT)
ax[1].set_ylim(0, max(cv)*1.2 if max(cv) else 1)
F.panel_tag(ax[1],'b','Death by attacker')

# (c) dAUC as dot + CI (held-out numbers; H2 predicts <0)  -- CHANGED from bars
pairs=[('POSSUM-B7','B7'),('POSSUM-B8','B8')]
y=np.arange(len(pairs))[::-1]
for yi,(lab,key) in zip(y,pairs):
    c=h['comparisons'][key]
    pt=c['delta_auc']; lo,hi=c['ci95']
    col = F.OKABE[5] if hi<0 else ('#7f7f7f' if lo<0<hi else F.OKABE[2])
    ax[2].errorbar(pt, yi, xerr=[[pt-lo],[hi-pt]], fmt='o',
                   color=col, ecolor=col, elinewidth=2.4, capsize=5,
                   markersize=10, markeredgecolor='black', markeredgewidth=1.0, zorder=3)
ax[2].axvline(0, color='black', lw=1.4, ls='--', zorder=1)
ax[2].set_yticks(y); ax[2].set_yticklabels([p for p,_ in pairs])
ax[2].set_ylim(-0.6, len(pairs)-0.4)
ax[2].set_xlabel(r'$\Delta$AUC (held-out)')
F.panel_tag(ax[2],'c','dAUC vs naive deaths')

# (d) response composition
def cls(o):
    o=(o or '').lower()
    if o.startswith('ok'): return 0
    if o=='exception': return 1
    return 2
def post_window(r):
    t0=onset_t(r); reads=r.get('hmi_reads') or []
    if t0 is None: return reads[-W:]
    win=[e for e in reads if isinstance(e,(list,tuple)) and e[0] is not None and e[0] >= t0]
    return win[:W] if win else reads[-W:]
def mode_frac(rs):
    acc=np.zeros(3); k=0
    for r_ in rs:
        win=post_window(r_); c=np.zeros(3)
        for e in win:
            o=e[1] if isinstance(e,(list,tuple)) and len(e)>1 else None
            c[cls(o)]+=1
        if c.sum()>0: acc+=c/c.sum(); k+=1
    return acc/k if k else np.zeros(3)
B7=[r for r in rows if r.get('mode')=='B7']
B8=[r for r in rows if r.get('mode')=='B8']
g=pd.read_csv('traces/failure_traces.csv.gz')
g=g[g['after_trigger']==1]
oc=g['outcome'].astype(str).str.lower()
is_ok=oc.str.startswith('ok')
is_nores=oc.str.contains('connection')|oc.str.contains('no_response')|oc.eq('error')
is_exc=oc.str.contains('exception') & ~is_nores
gv=np.array([is_ok.mean(), is_exc.mean(), (~is_ok & ~is_exc).mean()])
groups=['POSSUM','B7','B8','Genuine']
F3=[mode_frac(P_dead), mode_frac(B7), mode_frac(B8), gv]
labels=['ok','exception','no-response']
x=np.arange(len(groups)); bottom=np.zeros(len(groups))
for i,lab in enumerate(labels):
    seg=[fv[i] for fv in F3]
    ax[3].bar(x, seg, bottom=bottom, width=BW*1.3, color=F.OKABE[i], edgecolor='black', lw=F.BAR_EDGE, hatch=F.HATCHES[i], label=lab)
    bottom+=np.array(seg)
ax[3].set_xticks(x); ax[3].set_xticklabels(groups); ax[3].set_ylabel('Fraction'); ax[3].set_ylim(0,1)
F.panel_tag(ax[3],'d','Response composition')

dh,dl=ax[3].get_legend_handles_labels()
fig.legend(dh,dl,loc='lower center',bbox_to_anchor=(0.5,-0.08),ncol=3,frameon=True,fontsize=F.FS_LEGEND,handlelength=1.4,columnspacing=1.2,handletextpad=0.5)
fig.subplots_adjust(bottom=0.20)

F.save(fig,'figures/fig5_H2.pdf')
