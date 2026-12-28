import requests
import time
import json
import os
import subprocess
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# ============================================================
# SETTINGS
# ============================================================

RANKING_BASE_URL = (
    "https://initiald.sega.jp/inidac/json/ranking/v1/"
    "roundPoint/"
)

JAPAN_AREAS = range(47)

ACTIVE_MINUTES = 30
REFRESH_SECONDS = 60

WEBSITE_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

DATA_FILE = os.path.join(
    WEBSITE_DIR,
    "data.json"
)

GITHUB_DIR = WEBSITE_DIR

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Cache-Control": "no-cache"
}

# ============================================================
# ONLINE BATTLE RANK IDs
# ============================================================

ONLINE_RANKS = {
    "dcb98f86f149cf71d3707a1592072e781508dd5785ba6ef82abb079722176702": "Clear Green",

    "dcb98f86f149cf71d3707a1592072e7838f0811140c24238820dff2b82602a85": "Ruby",

    "dcb98f86f149cf71d3707a1592072e786401fd58eb36b5000ac46b76b01cbba6": "Clear Red",

    "dcb98f86f149cf71d3707a1592072e78b49ea4af21de42fa72062961ba565479": "Clear Blue",

    "dcb98f86f149cf71d3707a1592072e78b6e12126e2a1e4802ed8674342c946c2": "Emerald",

    "dcb98f86f149cf71d3707a1592072e78f41e679a54f693d3574f499da9559173": "Sapphire",
}

# ============================================================
# RANK ORDER
# ============================================================

RANK_ORDER = {
    "Pride": 7,
    "Ruby": 6,
    "Sapphire": 5,
    "Emerald": 4,
    "Clear Blue": 3,
    "Clear Red": 2,
    "Clear Green": 1,
    "Unknown Online Rank": 0,
}

RANKS = [
    "Pride",
    "Ruby",
    "Sapphire",
    "Emerald",
    "Clear Blue",
    "Clear Red",
    "Clear Green",
    "Unknown Online Rank",
]

# ============================================================
# DOWNLOAD RANKING
# ============================================================

def download_ranking():
    print("Downloading Japan ranking...")

    current_round_url = (
        "https://initiald.sega.jp/inidac/json/ranking/v1/"
        "currentRoundInfo.json"
    )

    response = requests.get(
        current_round_url,
        headers=HEADERS,
        timeout=30
    )
    response.raise_for_status()

    current_round = int(response.json())
    print(f"Current round: {current_round}")

    all_records = []
    successful_areas = 0
    failed_areas = []

    for area in JAPAN_AREAS:
        url = (
            RANKING_BASE_URL
            + f"rp_round-{current_round}_area-{area}.json"
        )

        try:
            response = requests.get(
                url,
                headers=HEADERS,
                timeout=30
            )
            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict) or "records" not in data:
                raise ValueError("Invalid ranking data")

            records = data["records"]

            if not isinstance(records, list):
                raise ValueError("records is not a list")

            all_records.extend(records)
            successful_areas += 1

            print(f"Area {area}: {len(records)} players")

        except Exception as e:
            failed_areas.append(area)
            print(f"Area {area} failed: {e}")

    print(f"Successful areas: {successful_areas}/47")
    print(f"Japan total records: {len(all_records)}")

    if successful_areas != 47:
        raise RuntimeError(
            f"Ranking download incomplete: "
            f"{successful_areas}/47 areas succeeded"
        )

    if not all_records:
        raise RuntimeError("Ranking data is empty")

    return all_records

# ============================================================
# GET PLAYER RANK
# ============================================================

def get_rank(player):

    # Pride players have a prideId
    if player.get("prideId"):

        return "Pride"

    rank_id = player.get(
        "onlineBattleRankId",
        ""
    )

    return ONLINE_RANKS.get(
        rank_id,
        "Unknown Online Rank"
    )

# ============================================================
# GET ACTIVITY STATUS
# ============================================================

def get_activity_status(update_time, now):

    age_seconds = (
        now - update_time
    ).total_seconds()

    age_minutes = age_seconds / 60

    if age_minutes < 15:

        return "green"

    elif age_minutes <= 30:

        return "yellow"

    else:

        return None

# ============================================================
# BUILD ACTIVE PLAYER DATA
# ============================================================

def get_active_players(records):

    now = datetime.now(ZoneInfo("Asia/Tokyo"))

    rank_players = {

        rank: []

        for rank in RANKS

    }

    for player in records:

        update_string = player.get(
            "updateDate"
        )

        if not update_string:

            continue

        try:

            update_time = datetime.strptime(
                update_string,
                "%Y/%m/%d %H:%M:%S"
            ).replace(tzinfo=ZoneInfo("Asia/Tokyo"))

        except ValueError:

            continue

        status = get_activity_status(
            update_time,
            now
        )

        # Older than 30 minutes
        # completely remove from website
        if status is None:

            continue

        rank = get_rank(player)

        try:

            point = int(
                player.get(
                    "point",
                    0
                )
            )

        except:

            point = 0

        player_data = {

            "name": player.get(
                "name",
                "UNKNOWN"
            ),

            "rank": rank,

            "point": point,

            "car": player.get(
                "carname",
                "?"
            ),

            "shop": player.get(
                "shopname",
                "?"
            ),

            "update": update_string,

            "status": status,

            "ageSeconds": int(
                (
                    now - update_time
                ).total_seconds()
            )

        }

        rank_players[rank].append(
            player_data
        )

    # ========================================================
    # SORT
    # ========================================================

    for rank in rank_players:

        rank_players[rank].sort(

            key=lambda player:
            player["point"],

            reverse=True

        )

    return rank_players

# ============================================================
# WRITE WEBSITE DATA
# ============================================================

def write_website_data(rank_players):

    now = datetime.now(ZoneInfo("Asia/Tokyo"))

    total = sum(
        len(players)
        for players in rank_players.values()
    )

    data = {

        "trackerTime":
            now.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),

        "activeSince":
            (
                now -
                timedelta(
                    minutes=ACTIVE_MINUTES
                )
            ).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),

        "total": total,

        "ranks": rank_players

    }

    os.makedirs(
        WEBSITE_DIR,
        exist_ok=True
    )

    temp_file = DATA_FILE + ".tmp"

    with open(
        temp_file,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2
        )

    os.replace(
        temp_file,
        DATA_FILE
    )

def update_github():
    try:

        # Stage the generated data
        subprocess.run(
            ["git", "add", "data.json"],
            cwd=GITHUB_DIR,
            check=True
        )

        # Check whether data.json actually changed
        result = subprocess.run(
            ["git", "diff", "--cached", "--quiet"],
            cwd=GITHUB_DIR
        )

        # Exit code 0 = no staged changes
        if result.returncode == 0:
            print("No GitHub data changes.")
            return

        # Commit the new data locally
        subprocess.run(
            [
                "git",
                "commit",
                "-m",
                "Update active player data"
            ],
            cwd=GITHUB_DIR,
            check=True
        )

        # Get the latest remote commits
        subprocess.run(
            ["git", "fetch", "origin"],
            cwd=GITHUB_DIR,
            check=True
        )

        # Rebase our new data commit on top of the latest GitHub data
        subprocess.run(
            ["git", "rebase", "origin/main"],
            cwd=GITHUB_DIR,
            check=True
        )

        # Push the rebased commit
        subprocess.run(
            ["git", "push", "origin", "main"],
            cwd=GITHUB_DIR,
            check=True
        )

        print("GitHub updated successfully.")

    except Exception as e:
        print("GitHub update failed:", e)


# ============================================================
# PRINT TERMINAL
# ============================================================

def print_terminal(rank_players):

    now = datetime.now(ZoneInfo("Asia/Tokyo"))


    print("=" * 78)

    print(
        "INITIAL D THE ARCADE - "
        "LIVE ACTIVE PLAYER TRACKER"
    )

    print("=" * 78)

    print(
        "Tracker time:",
        now.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    )

    print(
        "Showing players active within "
        "the last 30 minutes"
    )

    print()

    for rank in RANKS:

        players = rank_players[rank]

        print("-" * 78)

        print(
            f"### {rank} ({len(players)})"
        )

        print("-" * 78)

        if not players:

            print(
                "  No players"
            )

            continue

        for number, player in enumerate(
            players,
            start=1
        ):

            if player["status"] == "green":

                icon = "🟢"

            else:

                icon = "🟡"

            age_seconds = player[
                "ageSeconds"
            ]

            minutes = age_seconds // 60

            seconds = age_seconds % 60

            print(
                f"{number:3}. "
                f"{icon} "
                f"{player['name']} | "
                f"{player['point']:,} RP | "
                f"{player['car']} | "
                f"{player['shop']} | "
                f"{minutes}m {seconds}s ago"
            )

    print()

    print("=" * 78)

    print(
        "TOTAL SHOWN:",
        sum(
            len(players)
            for players
            in rank_players.values()
        )
    )

    print("=" * 78)

# ============================================================
# MAIN LOOP
# ============================================================

print()
print("=" * 78)
print(
    "INITIAL D THE ARCADE - "
    "LIVE ACTIVE PLAYER TRACKER"
)
print("=" * 78)
print(
    "🟢 <15 min = RECENTLY ACTIVE"
)
print(
    "🟡 15–30 min = POSSIBLY ACTIVE"
)
print(
    "Players older than 30 min are removed."
)
print("=" * 78)

try:

    records = download_ranking()

    rank_players = get_active_players(
        records
    )

    write_website_data(
        rank_players
    )

    print_terminal(
        rank_players
    )

    print()

    # GitHub push is handled by GitHub Actions

    print("Tracker run completed.")

except Exception as e:
    print("Tracker failed:", e)
    raise
