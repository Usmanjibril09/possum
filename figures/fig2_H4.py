import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np
rows=[json.loads(l) for l in open('results/episodes_test_final.jsonl')]
def sub(m): return [r for r in rows if r.get('mode')==m]
P, B = sub('POSSUM'), sub('B0')
def vals(rs, k): return np.array([r.get(k) for r in rs if r.get(k) is not None], float)
pl, bl = vals(P,'continuity_level'), vals(B,'continuity_level')
pp, bp = vals(P,'continuity_press'), vals(B,'continuity_press')

fig, ax = F.fig4(width=F.TEXTW)
BW=0.35; X=[0,0.6]

m=[pl.mean(), bl.mean()]
bars=ax[0].bar(X, m, width=F.SINGLE_BAR_W * (X[1] - X[0])); F.color_bars(bars)
ax[0].set_xticks(X); ax[0].set_xticklabels(['POSSUM','B0']); ax[0].set_xlim(-0.5,1.1)
ax[0].set_ylabel('Continuity (level)'); ax[0].set_ylim(0,1.05)
for x,v in zip(X,m): ax[0].text(x, v+0.02, f'{v:.3f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[0],'a','Level continuity')

m=[pp.mean(), bp.mean()]
bars=ax[1].bar(X, m, width=F.SINGLE_BAR_W * (X[1] - X[0])); F.color_bars(bars)
ax[1].set_xticks(X); ax[1].set_xticklabels(['POSSUM','B0']); ax[1].set_xlim(-0.5,1.1)
ax[1].set_ylabel('Continuity (press)'); ax[1].set_ylim(0,1.05)
for x,v in zip(X,m): ax[1].text(x, v+0.02, f'{v:.3f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[1],'b','Pressure continuity')

bp_=ax[2].boxplot([pl, bl], positions=X, widths=BW, patch_artist=True, showfliers=False)
for patch,c in zip(bp_['boxes'],[F.OKABE[2],F.OKABE[5]]): patch.set_facecolor(c); patch.set_edgecolor('black')
for med in bp_['medians']: med.set_color('black')
ax[2].set_xticks(X); ax[2].set_xticklabels(['POSSUM','B0']); ax[2].set_xlim(-0.5,1.1)
ax[2].set_ylabel('Continuity (level)'); ax[2].set_ylim(0,1.05)
F.panel_tag(ax[2],'c','Per-episode spread')

pv=sum(1 for r in P if (r.get('unsafe_s') or 0)>0)
bv=sum(1 for r in B if (r.get('unsafe_s') or 0)>0)
bars=ax[3].bar(X,[pv,bv],width=F.SINGLE_BAR_W * (X[1] - X[0])); F.color_bars(bars)
ax[3].set_xticks(X); ax[3].set_xticklabels(['POSSUM','B0']); ax[3].set_xlim(-0.5,1.1)
ax[3].set_ylabel('Unsafe episodes')
ymax=max(pv,bv,1); ax[3].set_ylim(0,ymax+1)
for x,v in zip(X,[pv,bv]): ax[3].text(x, v+0.05, str(v), ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[3],'d','Safety violations')

F.save(fig,'figures/fig2_H4.pdf')
