import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import os
import time
import anthropic
from dotenv import load_dotenv
from nba_api.stats.endpoints import commonteamroster, shotchartdetail
from nba_api.stats.static import teams as nba_teams

load_dotenv()

st.set_page_config(
    page_title="NBA Defensive Dashboard",
    page_icon="🏀",
    layout="wide"
)

st.title("🏀 NBA Defensive Gameplan Dashboard")

# ── Draw court ────────────────────────────────────────────────────
def draw_court(ax):
    ax.add_patch(patches.Rectangle((-80, -47.5), 160, 190,
                 linewidth=1, edgecolor='white', facecolor='none'))
    ax.add_patch(patches.Circle((0, 0), 7.5,
                 linewidth=1, edgecolor='white', facecolor='none'))
    ax.plot([-30, 30], [-7.5, -7.5], color='white', linewidth=2)
    ax.add_patch(patches.Arc((0, 0), 475, 475,
                 theta1=22, theta2=158,
                 linewidth=1, edgecolor='white'))
    ax.plot([-220, -220], [-47.5, 92.5], color='white', linewidth=1)
    ax.plot([220, 220],   [-47.5, 92.5], color='white', linewidth=1)
    ax.add_patch(patches.Arc((0, 142.5), 120, 120,
                 theta1=0, theta2=180,
                 linewidth=1, edgecolor='white'))
    ax.set_xlim(-250, 250)
    ax.set_ylim(-47.5, 470)
    ax.set_aspect('equal')
    ax.axis('off')

# ── Get all 30 NBA teams ──────────────────────────────────────────
all_teams     = nba_teams.get_teams()
team_names    = sorted([t['full_name'] for t in all_teams])
team_id_map   = {t['full_name']: t['id'] for t in all_teams}

# ── Sidebar ───────────────────────────────────────────────────────
st.sidebar.header("Select Team & Player")
selected_team = st.sidebar.selectbox("Choose a team", team_names)
team_id       = team_id_map[selected_team]

st.markdown(f"*{selected_team} — 2024-25 Season*")

# ── Cache folder for this team ────────────────────────────────────
safe_team     = selected_team.replace(' ', '_')
shot_folder   = f"data/shot_charts/{safe_team}"
os.makedirs(shot_folder, exist_ok=True)

# ── Load or download roster ───────────────────────────────────────
@st.cache_data
def get_roster(team_id, safe_team):
    roster = commonteamroster.CommonTeamRoster(
        team_id=team_id,
        season='2024-25'
    )
    return roster.get_data_frames()[0]

with st.spinner(f"Loading {selected_team} roster..."):
    roster_df = get_roster(team_id, safe_team)

# ── Load or download shot data per player ─────────────────────────
@st.cache_data
def get_shot_data(player_id, team_id, player_name, shot_folder):
    csv_path = f"{shot_folder}/{player_name}.csv"
    if os.path.exists(csv_path):
        return pd.read_csv(csv_path)
    shots = shotchartdetail.ShotChartDetail(
        player_id=player_id,
        team_id=team_id,
        season_nullable='2024-25',
        context_measure_simple='FGA'
    )
    df = shots.get_data_frames()[0]
    df.to_csv(csv_path, index=False)
    time.sleep(1)
    return df

# Download all players for this team on first load
missing = [
    row for _, row in roster_df.iterrows()
    if not os.path.exists(
        f"{shot_folder}/{row['PLAYER'].replace(' ', '_')}.csv"
    )
]

if missing:
    progress = st.progress(0, text="Downloading shot data...")
    for i, row in enumerate(missing):
        player_name = row['PLAYER'].replace(' ', '_')
        get_shot_data(
            row['PLAYER_ID'], team_id,
            player_name, shot_folder
        )
        progress.progress(
            (i + 1) / len(missing),
            text=f"Downloading {row['PLAYER']}..."
        )
    progress.empty()

# ── Player dropdown ───────────────────────────────────────────────
players = sorted([
    row['PLAYER'] for _, row in roster_df.iterrows()
])
selected_player = st.sidebar.selectbox("Choose a player", players)
player_file     = selected_player.replace(' ', '_')
csv_path        = f"{shot_folder}/{player_file}.csv"

# ── Load that player's shots ──────────────────────────────────────
df     = pd.read_csv(csv_path)
made   = df[df['SHOT_MADE_FLAG'] == 1]
missed = df[df['SHOT_MADE_FLAG'] == 0]
fg_pct = round(len(made) / len(df) * 100, 1) if len(df) > 0 else 0

# ── Metrics ───────────────────────────────────────────────────────
c1, c2, c3 = st.columns(3)
c1.metric("Total Attempts", len(df))
c2.metric("Total Makes",    len(made))
c3.metric("FG%",            f"{fg_pct}%")

st.divider()

# ── Heat map + gameplan side by side ──────────────────────────────
left, right = st.columns([1, 1])

with left:
    st.subheader(f"Shot Chart — {selected_player}")
    if len(df) >= 10:
        fig, ax = plt.subplots(figsize=(6, 5.5))
        fig.patch.set_facecolor('#1a1a2e')
        ax.set_facecolor('#1a1a2e')
        draw_court(ax)
        ax.hexbin(
            df['LOC_X'], df['LOC_Y'],
            gridsize=20, cmap='YlOrRd',
            alpha=0.75,
            extent=[-250, 250, -47.5, 470]
        )
        st.pyplot(fig)
        plt.close()
    else:
        st.info("Not enough shot data for this player.")

with right:
    st.subheader("Defensive Gameplan")

    gameplan_dir  = f"data/gameplans/{safe_team}"
    os.makedirs(gameplan_dir, exist_ok=True)
    gameplan_path = f"{gameplan_dir}/{player_file}.txt"

    if os.path.exists(gameplan_path):
        with open(gameplan_path, 'r') as f:
            content = f.read()
        if "GAMEPLAN:" in content:
            st.markdown(content.split("GAMEPLAN:")[1].strip())
        else:
            st.markdown(content)
    else:
        with st.spinner("Generating gameplan with Claude AI..."):
            client = anthropic.Anthropic(
                api_key=os.getenv("ANTHROPIC_API_KEY")
            )
            zone_stats = df.groupby('SHOT_ZONE_BASIC').agg(
                attempts=('SHOT_MADE_FLAG', 'count'),
                makes=('SHOT_MADE_FLAG',    'sum')
            ).reset_index()
            zone_stats['fg_pct'] = (
                zone_stats['makes'] /
                zone_stats['attempts'] * 100
            ).round(1)
            zone_stats = zone_stats.sort_values(
                'attempts', ascending=False
            )
            summary = "\n".join([
                f"- {r['SHOT_ZONE_BASIC']}: "
                f"{r['attempts']} attempts, {r['fg_pct']}% FG"
                for _, r in zone_stats.iterrows()
            ])
            message = client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=300,
                messages=[{"role": "user", "content":
                    f"You are an NBA defensive coordinator. "
                    f"Here is shot zone data for {selected_player} "
                    f"of the {selected_team}:\n{summary}\n\n"
                    f"Give a 3-bullet defensive gameplan. "
                    f"Be specific about hot/cold zones. "
                    f"Under 100 words."
                }]
            )
            gameplan = message.content[0].text
            with open(gameplan_path, 'w') as f:
                f.write(f"DEFENSIVE GAMEPLAN: {selected_player}\n")
                f.write("="*50 + "\n\n")
                f.write(f"SHOT ZONES:\n{summary}\n\n")
                f.write(f"GAMEPLAN:\n{gameplan}")
            st.markdown(gameplan)

st.divider()

# ── Full team strategy ────────────────────────────────────────────
st.subheader(f"{selected_team} — Full Team Defensive Strategy")
team_strategy_path = f"data/gameplans/{safe_team}/FULL_TEAM_STRATEGY.txt"

if os.path.exists(team_strategy_path):
    with open(team_strategy_path, 'r') as f:
        st.markdown(f.read())
else:
    if st.button("Generate Full Team Strategy"):
        with st.spinner("Generating team strategy with Claude AI..."):
            client = anthropic.Anthropic(
                api_key=os.getenv("ANTHROPIC_API_KEY")
            )
            all_gameplans = []
            for _, row in roster_df.iterrows():
                gp_path = (f"{gameplan_dir}/"
                           f"{row['PLAYER'].replace(' ', '_')}.txt")
                if os.path.exists(gp_path):
                    with open(gp_path, 'r') as f:
                        content = f.read()
                    if "GAMEPLAN:" in content:
                        all_gameplans.append(
                            f"{row['PLAYER']}:\n"
                            f"{content.split('GAMEPLAN:')[1].strip()}"
                        )

            if all_gameplans:
                team_summary = "\n\n".join(all_gameplans)
                team_msg = client.messages.create(
                    model="claude-sonnet-4-5",
                    max_tokens=400,
                    messages=[{"role": "user", "content":
                        f"You are an NBA head coach preparing to "
                        f"play against the {selected_team}.\n\n"
                        f"Individual defensive gameplans:\n"
                        f"{team_summary}\n\n"
                        f"Write a 5-bullet unified team defensive "
                        f"strategy. Under 150 words."
                    }]
                )
                strategy = team_msg.content[0].text
                with open(team_strategy_path, 'w') as f:
                    f.write(strategy)
                st.markdown(strategy)
            else:
                st.warning(
                    "Generate individual gameplans first by "
                    "clicking through each player."
                )
            