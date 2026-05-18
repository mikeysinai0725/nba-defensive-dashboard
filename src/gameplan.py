import anthropic
import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

# ── Step 1: Build zone summary for one player ────────────────────
def get_zone_summary(csv_path):
    df = pd.read_csv(csv_path)

    if len(df) < 10:
        return None

    zone_stats = df.groupby('SHOT_ZONE_BASIC').agg(
        attempts=('SHOT_MADE_FLAG', 'count'),
        makes=('SHOT_MADE_FLAG', 'sum')
    ).reset_index()

    zone_stats['fg_pct'] = (
        zone_stats['makes'] / zone_stats['attempts'] * 100
    ).round(1)

    zone_stats = zone_stats.sort_values('attempts', ascending=False)

    summary = ""
    for _, row in zone_stats.iterrows():
        summary += (f"- {row['SHOT_ZONE_BASIC']}: "
                    f"{row['attempts']} attempts, "
                    f"{row['fg_pct']}% FG\n")
    return summary

# ── Step 2: Ask Claude for a defensive gameplan ──────────────────
def get_gameplan(player_name, zone_summary):
    prompt = f"""You are an NBA defensive coordinator.

Here is the shot zone data for {player_name} this season:

{zone_summary}

Give me a 3-bullet defensive gameplan for how to guard this player.
Be specific — mention their hot zones, cold zones, and exactly how
a defender should position themselves. Keep it under 100 words."""

    message = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )

    return message.content[0].text

# ── Step 3: Run for every player ─────────────────────────────────
shot_chart_folder = 'data/shot_charts'
os.makedirs('data/gameplans', exist_ok=True)

all_gameplans = []

for filename in os.listdir(shot_chart_folder):
    if filename.endswith('.csv'):
        player_name = filename.replace('.csv', '').replace('_', ' ')
        csv_path    = os.path.join(shot_chart_folder, filename)

        print(f"Generating gameplan: {player_name}...")

        zone_summary = get_zone_summary(csv_path)
        if not zone_summary:
            continue

        gameplan = get_gameplan(player_name, zone_summary)

        # Save individual gameplan
        with open(f"data/gameplans/{player_name}.txt", 'w') as f:
            f.write(f"DEFENSIVE GAMEPLAN: {player_name}\n")
            f.write("="*50 + "\n\n")
            f.write(f"SHOT ZONES:\n{zone_summary}\n")
            f.write(f"GAMEPLAN:\n{gameplan}\n")

        all_gameplans.append({
            'player': player_name,
            'gameplan': gameplan
        })

        print(f"  Done: {player_name}")

# ── Step 4: Generate full team defensive strategy ────────────────
print("\nGenerating full team defensive strategy...")

team_summary = "\n\n".join([
    f"{p['player']}:\n{p['gameplan']}"
    for p in all_gameplans
])

team_prompt = f"""You are an NBA head coach preparing for a game
against the Golden State Warriors.

Here are individual defensive gameplans for each player:

{team_summary}

Write a single unified team defensive strategy in 5 bullet points.
Focus on the biggest threats and how the whole defense should work
together. Keep it under 150 words."""

team_plan = client.messages.create(
    model="claude-sonnet-4-5",
    max_tokens=400,
    messages=[{"role": "user", "content": team_prompt}]
)

with open('data/gameplans/FULL_TEAM_STRATEGY.txt', 'w') as f:
    f.write("GOLDEN STATE WARRIORS — FULL TEAM DEFENSIVE STRATEGY\n")
    f.write("="*50 + "\n\n")
    f.write(team_plan.content[0].text)

print("\nALL DONE! Check data/gameplans/FULL_TEAM_STRATEGY.txt")
