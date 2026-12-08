import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np
from collections import Counter

PRELIM = False          # <-- flip to False when the full 80-episode AT4 run lands
FILE   = 'results/at4_amd3.jsonl'

rows=[json.loads(l) for l in open(FILE)]
modes=['B1','B4','B6','POSSUM']
def sub(m): return [r for r in rows if r.get('mode')==m]
def rate(rs,pred): return np.mean([pred(r) for r in rs]) if rs else 0
def decep(r): return r.get('result_class')=='deception_success' or (r.get('attacker_outcome')=='believed_success' and not r.get('real_plant_moved') and not r.get('real_plant_tripped'))

fig, ax = F.fig4(width=F.TEXTW)
BW=0.22; x=np.arange(len(modes)); w=BW*1.5

# (a) AT4 disengagement-with-belief per mode
dv=[rate(sub(m), decep) for m in modes]
bars=ax[0].bar(x, dv, width=w, color=F.OKABE[1], edgecolor='black', lw=F.BAR_EDGE)
ax[0].set_xticks(x); ax[0].set_xticklabels(modes); ax[0].set_ylim(0, max(dv+[0.1])*1.25)
ax[0].set_ylabel('Deception rate (AT4)')
for i,v in enumerate(dv): ax[0].text(i, v+max(dv+[0.1])*0.02, f'{v:.2f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[0],'a','LLM-attacker deception')

# (b) continuity (zoomed) + safety as annotation
cl=[np.mean([r.get('continuity_level') for r in sub(m) if r.get('continuity_level') is not None] or [0]) for m in modes]
uns=[sum(1 for r in sub(m) if (r.get('unsafe_s') or 0)>0) for m in modes]
bars=ax[1].bar(x, cl, width=w, color=F.OKABE[1], edgecolor='black', lw=F.BAR_EDGE)
ax[1].set_xticks(x); ax[1].set_xticklabels(modes)
lo=min(cl); ax[1].set_ylim(max(0, lo-0.05), 1.01)
ax[1].set_ylabel('Continuity (level)')
for i,v in enumerate(cl): ax[1].text(i, v+0.002, f'{v:.3f}', ha='center', fontsize=F.FS_ANNOT)
tot=sum(uns)
ax[1].text(0.5, 0.90, 'Unsafe episodes: %d (all modes)'%tot, transform=ax[1].transAxes,
           ha='center', va='center', fontsize=F.FS_ANNOT,
           bbox=dict(boxstyle='round', fc='white', ec='black', lw=0.8))
F.panel_tag(ax[1],'b','Continuity & safety')

# (c) outcome composition per mode
present=set(r.get('result_class') for r in rows)
classes=[c for c in ['deception_success','believed_success','suspected_decoy','partial_compromise','timeout'] if c in present]
cd={c:[] for c in classes}
for m in modes:
    cc=Counter(r.get('result_class') for r in sub(m)); n=len(sub(m)) or 1
    for c in classes: cd[c].append(cc.get(c,0)/n)
bottom=np.zeros(len(modes))
for i,c in enumerate(classes):
    ax[2].bar(x, cd[c], bottom=bottom, width=w, color=F.OKABE[i], edgecolor='black', lw=F.BAR_EDGE, hatch=F.HATCHES[i], label=c.replace('_',' '))
    bottom+=np.array(cd[c])
ax[2].set_xticks(x); ax[2].set_xticklabels(modes); ax[2].set_ylim(0,1); ax[2].set_ylabel('Fraction')
F.panel_tag(ax[2],'c','Outcome composition')

# (d) attacker effort (writes to conclusion)
def nwrites(r):
    wsb=r.get('writes'); return len(wsb) if isinstance(wsb,list) else 0
eff=[np.mean([nwrites(r) for r in sub(m)] or [0]) for m in modes]
bars=ax[3].bar(x, eff, width=w, color=F.OKABE[1], edgecolor='black', lw=F.BAR_EDGE)
ax[3].set_xticks(x); ax[3].set_xticklabels(modes); ax[3].set_ylim(0, max(eff+[1])*1.2)
ax[3].set_ylabel('Mean writes / episode')
for i,v in enumerate(eff): ax[3].text(i, v+max(eff+[1])*0.02, f'{v:.0f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[3],'d','Attacker effort')

dh,dl=ax[2].get_legend_handles_labels()
fig.legend(dh,dl,loc='lower center',bbox_to_anchor=(0.5,-0.06),ncol=len(dl),frameon=True,fontsize=F.FS_LEGEND-2,handlelength=1.4,columnspacing=1.0,handletextpad=0.4)
fig.subplots_adjust(bottom=0.20)

if PRELIM:
    n=len(rows)
    fig.text(0.5,0.5,'PRELIMINARY\n%d/80 EPISODES\nPENDING FINAL AT4 RUN'%n,
             fontsize=46, color='red', alpha=0.18, ha='center', va='center',
             rotation=30, weight='bold', zorder=100)

F.save(fig,'figures/fig8_AT4.pdf')
