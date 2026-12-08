"""Master figure style for POSSUM paper. EDIT HERE ONLY — all figure scripts import this.
IEEE: columnwidth 3.5in, textwidth 7.16in. Fonts bumped above IEEE 9-10pt minimum for
column-width legibility on slight PDF zoom."""
import matplotlib as mpl
import matplotlib.pyplot as plt

# ---- sizes (inches) ----
# Canvas matched to reference figure: ~square 2x2 panels, large bold fonts.
COLW = 10.0         # single-col target (2x2 near-square), scaled to \\columnwidth in TeX
TEXTW = 14.0        # double-col target (wider, for many-category figures)
PANEL_H = 4.0       # per-panel height ~ square panels

# ---- font sizes (pt) — user-specified mapping (large; canvas scaled to match) ----
FS_TITLE  = 25      # panel titles
FS_LABEL  = 21      # axis labels
FS_BASE   = 18      # tick labels / default text
FS_LEGEND = 16      # legends
FS_ANNOT  = 15      # bar annotations
FS_CM     = 13      # confusion-matrix cell values
FS_PANEL  = 27      # (a)(b)(c)(d) tags, bold (slightly above title)

# ---- Okabe-Ito colorblind-safe palette ----
OKABE = ['#E69F00','#56B4E9','#009E73','#F0E442','#0072B2','#D55E00','#CC79A7','#000000']
# grayscale-safe hatches, cycled per bar alongside color
HATCHES = ['', '//', '\\\\', 'xx', '..', '++', 'oo', '**']

# ---- bar geometry (thin, not wide, per request) ----
SINGLE_BAR_W = 0.28    # fraction of spacing between adjacent category centers
BAR_W = 0.6         # fraction of category slot
BAR_EDGE = 1.2      # edge line width (keeps bars crisp in grayscale)

# ---- baseline code -> full name (single source of truth) ----
BASELINES = {
 'B0':'No-defence','B1':'Detect-and-block','B2':'Shadow-only','B3':'Static honeypot',
 'B4':'Physics-aware honeypot','B5':'LLM-emulated persona','B6':'DRL deception',
 'B7':'Naive death persona','B8':'Static fault persona','B9':'Replay compliance',
 'POSSUM':'POSSUM',
}
def name(code, short_if_long=True, maxlen=14):
    full = BASELINES.get(code, code)
    return code if (short_if_long and len(full) > maxlen) else full

def apply():
    mpl.rcParams.update({
        'font.family':'serif', 'font.serif':['Times New Roman','Times','DejaVu Serif'],
        'mathtext.fontset':'stix',
        'font.size':FS_BASE, 'axes.labelsize':FS_LABEL, 'axes.titlesize':FS_TITLE,
        'xtick.labelsize':FS_BASE, 'ytick.labelsize':FS_BASE, 'legend.fontsize':FS_LEGEND,
        'axes.linewidth':1.4, 'xtick.major.width':1.2, 'ytick.major.width':1.2,
        'xtick.major.size':5, 'ytick.major.size':5,
        'lines.linewidth':2.2, 'lines.markersize':7,
        'legend.frameon':True, 'legend.framealpha':0.9, 'legend.edgecolor':'0.7',
        'legend.handlelength':1.4, 'legend.handletextpad':0.5, 'legend.columnspacing':1.0,
        'axes.grid':True, 'grid.linewidth':0.8, 'grid.alpha':0.35, 'grid.linestyle':'-',
        'axes.axisbelow':True, 'figure.dpi':150, 'savefig.dpi':600, 'savefig.bbox':'tight',
        'savefig.pad_inches':0.02, 'pdf.fonttype':42, 'ps.fonttype':42,  # editable/embedded fonts
    })

def panel_tag(ax, letter, title=None):
    """(a)(b)(c)(d) tag top-left (bold), optional CENTERED panel title."""
    ax.text(-0.04, 1.04, f'({letter})', transform=ax.transAxes,
            fontsize=FS_PANEL, fontweight='bold', va='bottom', ha='left')
    if title:
        ax.set_title(title, fontsize=FS_TITLE, loc='center', pad=4)

def color_bars(bars):
    """Per-bar color + hatch cycling (grayscale-safe)."""
    for i,b in enumerate(bars):
        b.set_facecolor(OKABE[i % len(OKABE)])
        b.set_hatch(HATCHES[i % len(HATCHES)])
        b.set_edgecolor('black'); b.set_linewidth(BAR_EDGE)

def fig4(width=COLW):
    """2x2 near-square panels (matches reference). Returns fig, flat [a,b,c,d]."""
    h = width * 0.8          # near-square overall; each panel ~square
    fig, axs = plt.subplots(2, 2, figsize=(width, h))
    return fig, axs.flatten()

def save(fig, path):
    fig.tight_layout(pad=0.4, h_pad=0.9, w_pad=0.9)
    fig.savefig(path)
    fig.savefig(path.replace('.pdf','.png'))
    print('wrote', path, 'and .png')
