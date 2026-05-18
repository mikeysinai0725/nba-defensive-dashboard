from nba_api.stats.endpoints import commonteamroster, shotchartdetail
from nba_api.stats.static import teams
import pandas as pd
import time
import os

# Get the team ID
def get_team_id(team_name):
    all_teams = teams.get_teams()
    team = [t for t in all_teams if t['full_name'] == team_name][0]
    return team['id']

team_id = get_team_id("Golden State Warriors")
print("Team ID found:", team_id)

# Pull the roster
roster = commonteamroster.CommonTeamRoster(
    team_id=team_id,
    season='2024-25'
)
roster_df = roster.get_data_frames()[0]
print(roster_df[['PLAYER', 'PLAYER_ID']])
# Download shot charts for every player
os.makedirs('data/shot_charts', exist_ok=True)

for _, row in roster_df.iterrows():
    player_id   = row['PLAYER_ID']
    player_name = row['PLAYER'].replace(' ', '_')

    print(f"Downloading: {player_name}...")

    shots = shotchartdetail.ShotChartDetail(
        player_id=player_id,
        team_id=team_id,
        season_nullable='2024-25',
        context_measure_simple='FGA'
    )

    df = shots.get_data_frames()[0]
    df.to_csv(f'data/shot_charts/{player_name}.csv', index=False)

    print(f"  Saved {len(df)} shots")
    time.sleep(1)

print("ALL DONE! Check your data/shot_charts folder.")
