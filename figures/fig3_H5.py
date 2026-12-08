import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np
def load(p): return [json.loads(l) for l in open(p)]
G = load('results/h5_graded.jsonl')
A = load('results/h5_ab5.jsonl')

def reached_compliant(r):
    for t in (r.get('transitions') or []):
        s = t[1] if isinstance(t,(list,tuple)) and len(t)>1 else t
        if isinstance(s,str) and 'COMPLIANT' in s: return True
    return False
def cont(rs): return np.array([r.get('continuity_level') for r in rs if r.get('continuity_level') is not None], float)

gl, al = cont(G), cont(A)
fig, ax = F.fig4(width=F.TEXTW)
BW=0.22; X=[0,0.5]; LAB=['Graded','AB5']

fp=[np.mean([reached_compliant(r) for r in G]), np.mean([reached_compliant(r) for r in A])]
bars=ax[0].bar(X, fp, width=F.SINGLE_BAR_W * (X[1] - X[0])); F.color_bars(bars)
ax[0].set_xticks(X); ax[0].set_xticklabels(LAB); ax[0].set_xlim(-0.4,0.9)
ax[0].set_ylabel('Benign -> COMPLIANT rate'); ax[0].set_ylim(0,1.05)
for x,v in zip(X,fp): ax[0].text(x, v+0.02, f'{v:.2f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[0],'a','False-positive rate')

m=[gl.mean(), al.mean()]
bars=ax[1].bar(X, m, width=F.SINGLE_BAR_W * (X[1] - X[0])); F.color_bars(bars)
ax[1].set_xticks(X); ax[1].set_xticklabels(LAB); ax[1].set_xlim(-0.4,0.9)
ax[1].set_ylabel('Continuity (level)'); ax[1].set_ylim(0,1.05)
for x,v in zip(X,m): ax[1].text(x, v+0.02, f'{v:.3f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[1],'b','Benign continuity')

bp_=ax[2].boxplot([gl, al], positions=X, widths=BW, patch_artist=True, showfliers=False)
for patch,c in zip(bp_['boxes'],[F.OKABE[2],F.OKABE[5]]): patch.set_facecolor(c); patch.set_edgecolor('black')
for med in bp_['medians']: med.set_color('black')
ax[2].set_xticks(X); ax[2].set_xticklabels(LAB); ax[2].set_xlim(-0.4,0.9)
ax[2].set_ylabel('Continuity (level)'); ax[2].set_ylim(0,1.05)
F.panel_tag(ax[2],'c','Per-episode spread')

states=['NORMAL','WATCHFUL','COMPLIANT']
def highest(r):
    h='NORMAL'
    for t in (r.get('transitions') or []):
        s = t[1] if isinstance(t,(list,tuple)) and len(t)>1 else t
        for st in states:
            if isinstance(s,str) and st in s: h=st
    return h
def frac(rs):
    n=len(rs) or 1
    return [sum(1 for r in rs if highest(r)==st)/n for st in states]
fg, fa = frac(G), frac(A)
bottom=np.zeros(2)
for i,st in enumerate(states):
    ax[3].bar(X,[fg[i],fa[i]],bottom=bottom,width=BW,color=F.OKABE[i],edgecolor='black',lw=F.BAR_EDGE,hatch=F.HATCHES[i],label=st)
    bottom+=np.array([fg[i],fa[i]])
ax[3].set_xticks(X); ax[3].set_xticklabels(LAB); ax[3].set_xlim(-0.4,0.9)
ax[3].set_ylabel('Fraction'); ax[3].set_ylim(0,1)
F.panel_tag(ax[3],'d','State reached')

dh,dl=ax[3].get_legend_handles_labels()
fig.legend(dh,dl,loc='lower center',bbox_to_anchor=(0.5,-0.08),ncol=3,frameon=True,fontsize=F.FS_LEGEND,handlelength=1.4,columnspacing=1.2,handletextpad=0.5)
fig.subplots_adjust(bottom=0.20)

F.save(fig,'figures/fig3_H5.pdf')
