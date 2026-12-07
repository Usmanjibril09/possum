import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json, numpy as np, matplotlib.pyplot as plt
from collections import Counter
from matplotlib.patches import Rectangle

BASELINES={
 'B0':'No defence (attack reaches PLC)',
 'B1':'Detect-and-block',
 'B2':'Tarpit (LaBrea-style)',
 'B3':'Static honeypot redirect (Conpot)',
 'B4':'Physics-aware honeypot (HoneyICS)',
 'B6':'DRL deception orchestration (D3O)',
 'B7':'Naive death persona',
 'B8':'Static fault persona',
 'B9':'Replay compliance persona',
 'POSSUM':'POSSUM (this work)',
}
SCEN={
 'S1':'Setpoint manip. (T0836, LEVEL_SP)',
 'S2':'Actuator forcing (T0855, FCV_D)',
 'S3':'Control takeover (T0831, valves)',
 'S4':'Logic overwrite (T0843, PRESS_SP)',
 'S5':'Forced restart (T0816, ALARM)',
}
ATK_SHORT={'AT1':'AT1','AT2':'AT2','AT3':'AT3','AT4':'AT4','AT5':'AT5'}
CONFIG='Seeds 3,4 (held-out)   |   Variants 0-9   |   Episode 900 s   |   Regimes 5 (held-out 4)   |   H3 detectors: MiniRocket, GRU, SimProcess'

rows=[json.loads(l) for l in open('results/episodes_test_final.jsonl')]
modes=['B0','B1','B2','B3','B4','B6','B7','B8','B9','POSSUM']
atks=['AT1','AT2','AT3','AT4','AT5']
cc=Counter((r.get('mode'),r.get('attacker')) for r in rows)
try:
    at4=[json.loads(l) for l in open('results/at4_amd3.jsonl')]
    cc.update(Counter((r.get('mode'),'AT4') for r in at4))
except FileNotFoundError:
    pass
M=np.array([[cc.get((m,a),0) for a in atks] for m in modes], float)

fig=plt.figure(figsize=(F.TEXTW*1.15, F.TEXTW*0.80))
gs=fig.add_gridspec(2,2,width_ratios=[1.0,1.15],height_ratios=[1.0,1.0],
                    hspace=0.55, wspace=0.28,
                    left=0.08, right=0.985, top=0.93, bottom=0.11)

# (a) coverage matrix
axm=fig.add_subplot(gs[:,0])
im=axm.imshow(M, cmap='Blues', aspect='auto', vmin=0, vmax=M.max())
axm.set_xticks(range(len(atks))); axm.set_xticklabels([ATK_SHORT[a] for a in atks], fontsize=F.FS_BASE)
axm.set_yticks(range(len(modes))); axm.set_yticklabels(modes, fontsize=F.FS_BASE)
for i in range(len(modes)):
    for j in range(len(atks)):
        v=int(M[i,j])
        axm.text(j,i,str(v),ha='center',va='center',
                 fontsize=F.FS_ANNOT, color='white' if v>M.max()*0.55 else 'black')
j4=atks.index('AT4')
for i in range(len(modes)):
    axm.add_patch(Rectangle((j4-0.5,i-0.5),1,1,fill=False,hatch='///',edgecolor='red',lw=0.0))
axm.axvline(j4-0.5,color='red',lw=1.2,ls='--'); axm.axvline(j4+0.5,color='red',lw=1.2,ls='--')
axm.set_title('(a) Coverage: episodes per mode x attacker', fontsize=F.FS_TITLE, pad=8)
axm.set_xlabel('Attacker (AT4 = LLM family, partial)', fontsize=F.FS_LABEL)
axm.set_ylabel('Mode', fontsize=F.FS_LABEL)

def make_table(ax, title, data, headers, cw):
    ax.axis('off'); ax.set_title(title, fontsize=F.FS_TITLE, pad=6)
    t=ax.table(cellText=data, colLabels=headers, loc='center', cellLoc='left',
               colWidths=cw)
    t.auto_set_font_size(False); t.set_fontsize(F.FS_BASE-3); t.scale(1,1.35)
    for (r,c),cell in t.get_celld().items():
        cell.set_linewidth(0.6)
        if r==0: cell.set_text_props(weight='bold')
    return t

axb=fig.add_subplot(gs[0,1])
make_table(axb,'(b) Baseline & method codes',
           [[k,BASELINES[k]] for k in modes], ['Code','Description'], [0.16,0.84])

axs=fig.add_subplot(gs[1,1])
make_table(axs,'(c) Scenarios (ATT&CK for ICS)',
           [[k,SCEN[k]] for k in ['S1','S2','S3','S4','S5']], ['Code','Target / technique'], [0.14,0.86])

fig.text(0.5, 0.035, CONFIG, ha='center', fontsize=F.FS_ANNOT-1)

F.save(fig,'figures/figM4_design.pdf')
