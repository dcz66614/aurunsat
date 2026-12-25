import json
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = json.load(open(os.path.join(ROOT, 'results', 'summary.json')))
os.makedirs(os.path.join(ROOT, 'figures'), exist_ok=True)

# Fig 1: strict rate by LastModified year + headline + orphans
by = s['sensitivities']['by_year']
labels = ['<=2022', '2023', '2024', '2025', '2026']
vals = [by[y]['pct'] for y in labels]
fig, ax = plt.subplots(figsize=(6.2, 3.4))
bars = ax.bar(labels, vals, color='#4c72b0')
ax.axhline(s['headline']['pct'], color='#c44e52', linestyle='--',
           label=f"headline {s['headline']['pct']:.2f}%")
ax.axhline(s['sensitivities']['orphans_only']['pct'], color='gray',
           linestyle=':', label='orphans only '
           f"{s['sensitivities']['orphans_only']['pct']:.2f}%")
for b, y in zip(bars, labels):
    ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.03,
            f"{by[y]['k']}/{by[y]['n']:,}", ha='center', fontsize=8)
ax.set_ylabel('strict (% of eligible)')
ax.set_xlabel('LastModified year (maintained packages)')
ax.set_ylim(0, 2.35)
ax.legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(ROOT, 'figures', 'fig1_by_year.pdf'))
fig.savefig(os.path.join(ROOT, 'figures', 'fig1_by_year.png'), dpi=200)
plt.close(fig)

# Fig 2: top unsatisfied dep names
top = s['decomposition']['top_unsatisfied_dep_names_packages'][:12]
names = [t[0] for t in top][::-1]
counts = [t[1] for t in top][::-1]
fig, ax = plt.subplots(figsize=(6.2, 3.8))
ax.barh(names, counts, color='#55a868')
for i, c in enumerate(counts):
    ax.text(c + 0.7, i, str(c), va='center', fontsize=8)
ax.set_xlabel('strict packages with this unsatisfied dependency')
ax.set_xlim(0, max(counts) * 1.18)
fig.tight_layout()
fig.savefig(os.path.join(ROOT, 'figures', 'fig2_top_deps.pdf'), bbox_inches='tight', pad_inches=0.08)
fig.savefig(os.path.join(ROOT, 'figures', 'fig2_top_deps.png'), dpi=200, bbox_inches='tight', pad_inches=0.08)
plt.close(fig)
print('figures done')
