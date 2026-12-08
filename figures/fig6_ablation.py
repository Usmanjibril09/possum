import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np
files=[('results/episodes_test_decoy2.jsonl','Full'),
       ('results/ablation_decoy_A1.jsonl','A1'),
       ('results/ablation_decoy_A4.jsonl','A4'),
       ('results/ablation_decoy_A5.jsonl','A5')]
D={lab:[json.loads(l) for l in open(f)] for f,lab in files}
labs=[lab for _,lab in files]
def at3(rs): return [r for r in rs if r.get('attacker')=='AT3']

fig, ax = F.fig4(width=F.TEXTW)
BW=0.22

det=[np.mean([r.get('attacker_outcome')=='suspected_decoy' for r in at3(D[l])]) for l in labs]
x=np.arange(len(labs))
bars=ax[0].bar(x, det, width=F.SINGLE_BAR_W); F.color_bars(bars)
ax[0].set_xticks(x); ax[0].set_xticklabels(labs); ax[0].set_ylim(0,1.05)
ax[0].set_ylabel('AT3 decoy-detection rate')
for i,v in enumerate(det): ax[0].text(i, v+0.02, f'{v:.2f}', ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[0],'a','Detectability by variant')

uns=[sum(1 for r in D[l] if (r.get('unsafe_s') or 0)>0) for l in labs]
bars=ax[1].bar(x, uns, width=F.SINGLE_BAR_W); F.color_bars(bars)
ax[1].set_xticks(x); ax[1].set_xticklabels(labs)
ax[1].set_ylabel('Unsafe episodes')
ymax=max(uns+[1]); ax[1].set_ylim(0, ymax+1)
for i,v in enumerate(uns): ax[1].text(i, v+0.03, str(v), ha='center', fontsize=F.FS_ANNOT)
F.panel_tag(ax[1],'b','Safety invariance')

scns=sorted(set(r.get('scenario') for r in at3(D['Full'])))
def by_scn(l):
    rs=at3(D[l]); out=[]
    for s in scns:
        ss=[r for r in rs if r.get('scenario')==s]
        out.append(np.mean([r.get('attacker_outcome')=='suspected_decoy' for r in ss]) if ss else 0)
    return out
full_s, a1_s = by_scn('Full'), by_scn('A1')
x2=np.arange(len(scns)); w=BW
ax[2].bar(x2-w/2, full_s, w, color=F.OKABE[2], edgecolor='black', lw=F.BAR_EDGE, hatch='//', label='Full')
ax[2].bar(x2+w/2, a1_s, w, color=F.OKABE[5], edgecolor='black', lw=F.BAR_EDGE, hatch='\\\\', label='A1')
ax[2].set_xticks(x2); ax[2].set_xticklabels(scns); ax[2].set_ylim(0,1.05)
ax[2].set_ylabel('AT3 detection rate'); ax[2].legend(loc='lower right')
F.panel_tag(ax[2],'c','S1 artifact (Full vs A1)')

def lvl(l):
    return [r.get('real_level_max') for r in at3(D[l])
            if r.get('scenario')=='S1' and r.get('real_level_max') is not None]
fl, a1l = lvl('Full'), lvl('A1')
bp_=ax[3].boxplot([fl, a1l], positions=[0,0.5], widths=BW, patch_artist=True, showfliers=True)
for patch,c in zip(bp_['boxes'],[F.OKABE[2],F.OKABE[5]]): patch.set_facecolor(c); patch.set_edgecolor('black')
for med in bp_['medians']: med.set_color('black')
ax[3].axhline(81, color='red', lw=1.0, ls='--', label='AT3 threshold')
ax[3].set_xticks([0,0.5]); ax[3].set_xticklabels(['Full','A1']); ax[3].set_xlim(-0.4,0.9)
ax[3].set_ylabel('real_level_max (S1)'); ax[3].legend(loc='upper left')
F.panel_tag(ax[3],'d','LEVEL vs threshold')

F.save(fig,'figures/fig6_ablation.pdf')
