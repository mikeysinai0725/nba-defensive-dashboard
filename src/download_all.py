from nba_api.stats.endpoints import commonteamroster, shotchartdetail
from nba_api.stats.static import teams as nba_teams
import pandas as pd
import os
import time

all_teams = nba_teams.get_teams()

total_teams   = len(all_teams)
total_players = 0
skipped       = 0

for team_num, team in enumerate(all_teams, 1):
    team_name = team['full_name']
    team_id   = team['id']
    safe_name = team_name.replace(' ', '_')
    folder    = f"data/shot_charts/{safe_name}"
    os.makedirs(folder, exist_ok=True)

    print(f"\n[{team_num}/{total_teams}] {team_name}")

    # Get roster
    try:
        roster = commonteamroster.CommonTeamRoster(
            team_id=team_id,
            season='2024-25'
        )
        roster_df = roster.get_data_frames()[0]
        time.sleep(1)
    except Exception as e:
        print(f"  Could not get roster: {e}")
        continue

    # Download each player
    for _, row in roster_df.iterrows():
        player_name = row['PLAYER'].replace(' ', '_')
        player_id   = row['PLAYER_ID']
        csv_path    = f"{folder}/{player_name}.csv"

        # Skip if already downloaded
        if os.path.exists(csv_path):
            print(f"  Skipping {player_name} — already saved")
            skipped += 1
            continue

        try:
            shots = shotchartdetail.ShotChartDetail(
                player_id=player_id,
                team_id=team_id,
                season_nullable='2024-25',
                context_measure_simple='FGA'
            )
            df = shots.get_data_frames()[0]
            df.to_csv(csv_path, index=False)
            total_players += 1
            print(f"  Saved {player_name} — {len(df)} shots")
            time.sleep(1)

        except Exception as e:
            print(f"  Error on {player_name}: {e}")
            time.sleep(2)
            continue

print(f"\n ALL DONE!")
print(f" {total_players} players downloaded")
print(f" {skipped} players skipped (already existed)")
