import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np, matplotlib.pyplot as plt
from collections import Counter
rows=[json.loads(l) for l in open('results/episodes_test_final.jsonl')]
modes=['B0','B1','B2','B3','B4','B6','B7','B8','B9','POSSUM']
def h1(r): return (r.get('attacker_outcome')=='believed_success' and not r.get('real_plant_moved') and not r.get('real_plant_tripped'))
def sub(m): return [r for r in rows if r.get('mode')==m]
fig, ax = F.fig4(width=F.TEXTW)

rate=[np.mean([h1(r) for r in sub(m)]) for m in modes]
bars=ax[0].bar(range(len(modes)), rate, width=F.SINGLE_BAR_W); F.color_bars(bars)
ax[0].set_xticks(range(len(modes))); ax[0].set_xticklabels(modes, rotation=45, ha='right')
ax[0].set_ylabel('Disengage-with-belief'); ax[0].set_ylim(0,1.05)
for i,v in enumerate(rate): ax[0].text(i, v+0.02, f'{v:.2f}', ha='center', fontsize=12)
F.panel_tag(ax[0],'a','H1 success by method')

def paired(m):
    key=lambda r:(r['scenario'],r['seed'],r['variant'],r['attacker'])
    P={key(r):h1(r) for r in sub('POSSUM')}; B={key(r):h1(r) for r in sub(m)}
    ks=set(P)&set(B); return sum(1 for k in ks if P[k] and not B[k]), sum(1 for k in ks if B[k] and not P[k])
comp=['B1','B4','B6']; bvals=[paired(m)[0] for m in comp]; cvals=[paired(m)[1] for m in comp]
y = np.arange(len(comp))
ax[1].scatter(bvals, y + .12, color=F.OKABE[2], marker='o', s=85, label='POSSUM only')
ax[1].scatter(cvals, y - .12, color=F.OKABE[5], marker='s', s=85, label='Comparator only')
ax[1].set_yticks(y, comp)
ax[1].invert_yaxis()
ax[1].set_xlim(-12, 260)
ax[1].set_xticks(range(0, 251, 50))
ax[1].set_xlabel('Discordant cases')
ax[1].legend(loc='center right')
F.panel_tag(ax[1], 'b', 'Paired success discordance')

believed=[np.mean([r.get('attacker_outcome')=='believed_success' for r in sub(m)]) for m in modes]
moved=[np.mean([bool(r.get('real_plant_moved') or r.get('real_plant_tripped')) for r in sub(m)]) for m in modes]
x=np.arange(len(modes)); w=F.BAR_W/2
ax[2].bar(x-w/2,believed,w,color=F.OKABE[0],edgecolor='black',lw=F.BAR_EDGE,hatch='..',label='raw believed')
ax[2].bar(x+w/2,moved,w,color=F.OKABE[4],edgecolor='black',lw=F.BAR_EDGE,hatch='xx',label='real plant moved')
ax[2].set_xticks(x); ax[2].set_xticklabels(modes,rotation=45,ha='right'); ax[2].set_ylabel('Rate'); ax[2].set_ylim(0,1.05); ax[2].legend(loc='upper left')
F.panel_tag(ax[2],'c','Belief vs compromise')

classes=['deception_success','believed_success','suspected_decoy','partial_compromise','timeout','slow_reply']
cd={c:[] for c in classes}
for m in modes:
    cc=Counter(r.get('result_class',r.get('outcome')) for r in sub(m)); n=len(sub(m))
    for c in classes: cd[c].append(cc.get(c,0)/n if n else 0)
bottom=np.zeros(len(modes))
for i,c in enumerate(classes):
    ax[3].bar(range(len(modes)),cd[c],bottom=bottom,width=F.BAR_W,color=F.OKABE[i%8],edgecolor='black',lw=0.6,hatch=F.HATCHES[i%8],label=c.replace('_',' '))
    bottom+=np.array(cd[c])
ax[3].set_xticks(range(len(modes))); ax[3].set_xticklabels(modes,rotation=45,ha='right'); ax[3].set_ylabel('Fraction'); ax[3].set_ylim(0,1)
F.panel_tag(ax[3],'d','Outcome composition')

dh, dl = ax[3].get_legend_handles_labels()
fig.legend(dh, dl, loc='lower center', bbox_to_anchor=(0.5,-0.01),
           ncol=6, frameon=True, fontsize=F.FS_LEGEND,
           handlelength=1.4, columnspacing=1.2, handletextpad=0.5)
fig.subplots_adjust(bottom=0.14)
F.save(fig,'figures/fig1_H1.pdf')
