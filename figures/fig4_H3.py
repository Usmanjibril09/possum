import sys; sys.path.insert(0,'figures')
import figstyle as F; F.apply()
import json
import matplotlib.pyplot as plt

def load(path):
    return json.load(open(path))

d1 = load('results/stats_h3.json')['POSSUM']
d2 = load('results/stats_h3_d2_grouped.json')['POSSUM']
d4 = load('results/stats_h3_d4_grouped.json')['POSSUM']

# (plant_label, data_dict, [detector keys present in that file])
PLANTS = [
    ('D1 (boiler, live)',  d1, [('minirocket','MiniRocket'),('gru','GRU'),('simprocess','SimProcess')]),
    ('D2 (HAI)',           d2, [('minirocket','MiniRocket'),('gru','GRU'),('summary_ridge','Summary ridge')]),
    ('D4 (QAPPD)',         d4, [('minirocket','MiniRocket'),('gru','GRU'),('summary_ridge','Summary ridge')]),
]

rows = []   # (label, delta, lo, hi, supported)
for plant, data, dets in PLANTS:
    for key, dname in dets:
        cell = data.get(key)
        if not cell or cell.get('ci95') is None: 
            continue
        delta = cell['delta_mean']; lo, hi = cell['ci95']
        cat = 'sup' if hi < 0 else ('neg' if lo > 0 else 'inc')
        rows.append((f'{plant} — {dname}', delta, lo, hi, cat))

rows.reverse()   # top-to-bottom reads D1->D4
ys = range(len(rows))

fig, ax = plt.subplots(figsize=(F.COLW, F.COLW*0.72))
ax.axvline(0, color='black', lw=1.6, ls='--', zorder=1)

COL = {'sup': F.OKABE[2], 'neg': F.OKABE[5], 'inc': '#7f7f7f'}
for y,(label,delta,lo,hi,cat) in zip(ys, rows):
    col = COL[cat]   # green supported, vermillion wrong-direction, grey inconclusive
    ax.errorbar(delta, y, xerr=[[delta-lo],[hi-delta]], fmt='o',
                color=col, ecolor=col, elinewidth=2.4, capsize=5,
                markersize=10, markeredgecolor='black', markeredgewidth=1.0, zorder=3)

ax.set_yticks(list(ys)); ax.set_yticklabels([r[0] for r in rows], fontsize=F.FS_BASE-5)
ax.tick_params(axis='x', labelsize=F.FS_BASE-5)
ax.set_xlabel(r'$\Delta = d_{\mathrm{attack}} - d_{\mathrm{normal}}$', fontsize=F.FS_LABEL-6)
ax.set_title(r'Reference-dependent detectability (H3 predicts $\Delta<0$)', fontsize=F.FS_TITLE-8, pad=6)

# shade the H3-supported region (Delta<0)
xmin,xmax = ax.get_xlim()
ax.axvspan(xmin, 0, color=F.OKABE[2], alpha=0.06, zorder=0)
ax.set_xlim(xmin, xmax)

from matplotlib.lines import Line2D
leg = [Line2D([0],[0],marker='o',color='w',markerfacecolor=F.OKABE[2],markeredgecolor='black',markersize=10,label=r'H3 supported ($\Delta<0$)'),
       Line2D([0],[0],marker='o',color='w',markerfacecolor=F.OKABE[5],markeredgecolor='black',markersize=10,label=r'H3 not supported (wrong direction)'),
       Line2D([0],[0],marker='o',color='w',markerfacecolor='#7f7f7f',markeredgecolor='black',markersize=10,label=r'Inconclusive (CI crosses 0)')]
ax.legend(handles=leg, loc='lower right', fontsize=F.FS_LEGEND-5, framealpha=0.95)

F.save(fig, 'figures/fig4_H3.pdf')
