import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import os

# ── Draw court ───────────────────────────────────────────────────
def draw_court(ax):
    ax.add_patch(patches.Rectangle((-80, -47.5), 160, 190,
                 linewidth=1, edgecolor='black', facecolor='none'))
    ax.add_patch(patches.Circle((0, 0), 7.5,
                 linewidth=1, edgecolor='black', facecolor='none'))
    ax.plot([-30, 30], [-7.5, -7.5], color='black', linewidth=2)
    ax.add_patch(patches.Arc((0, 0), 475, 475,
                 theta1=22, theta2=158,
                 linewidth=1, edgecolor='black'))
    ax.plot([-220, -220], [-47.5, 92.5], color='black', linewidth=1)
    ax.plot([220, 220],   [-47.5, 92.5], color='black', linewidth=1)
    ax.add_patch(patches.Arc((0, 142.5), 120, 120,
                 theta1=0, theta2=180,
                 linewidth=1, edgecolor='black'))
    ax.set_xlim(-250, 250)
    ax.set_ylim(-47.5, 470)
    ax.set_aspect('equal')
    ax.axis('off')

# ── Make heat map ────────────────────────────────────────────────
def make_heatmap(csv_path, player_name):
    df = pd.read_csv(csv_path)

    if len(df) < 10:
        print(f"  Skipping {player_name} — not enough shots")
        return

    fig, ax = plt.subplots(figsize=(8, 7))
    fig.patch.set_facecolor('#1a1a2e')
    ax.set_facecolor('#1a1a2e')

    draw_court(ax)

    # Heat map layer — density of all shot attempts
    ax.hexbin(
        df['LOC_X'], df['LOC_Y'],
        gridsize=20,
        cmap='YlOrRd',
        alpha=0.75,
        extent=[-250, 250, -47.5, 470]
    )

    # FG% zones — overlay colored dots sized by attempts
    zone_stats = df.groupby('SHOT_ZONE_BASIC').agg(
        attempts=('SHOT_MADE_FLAG', 'count'),
        makes=('SHOT_MADE_FLAG', 'sum')
    ).reset_index()
    zone_stats['fg_pct'] = zone_stats['makes'] / zone_stats['attempts']

    # Title
    total_made = df['SHOT_MADE_FLAG'].sum()
    fg_pct     = round(total_made / len(df) * 100, 1)
    ax.set_title(
        f"{player_name.replace('_', ' ')}  |  FG% {fg_pct}%  |  {len(df)} attempts",
        fontsize=13, pad=12, color='white', fontweight='bold'
    )

    # Save
    os.makedirs('data/heatmaps', exist_ok=True)
    out_path = f"data/heatmaps/{player_name}.png"
    plt.savefig(out_path, dpi=150, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close()
    print(f"  Saved: {out_path}")

# ── Run for every player ─────────────────────────────────────────
shot_chart_folder = 'data/shot_charts'

for filename in os.listdir(shot_chart_folder):
    if filename.endswith('.csv'):
        player_name = filename.replace('.csv', '')
        csv_path    = os.path.join(shot_chart_folder, filename)
        print(f"Generating: {player_name}")
        make_heatmap(csv_path, player_name)

print("ALL DONE! Check your data/heatmaps folder.")
