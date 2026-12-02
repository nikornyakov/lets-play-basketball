import argparse
import asyncio
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from bot_base import TelegramBotBase

COMP_ID = 151600
TEAM_ID = 42473
API_URL = f"https://reg.infobasket.su/Comp/GetCalendar/?comps={COMP_ID}"
STATE_FILE = os.getenv("STATE_FILE", "game_posts_state.json")
LOG_FILE = os.getenv("LOG_FILE", "game_posts.log")
STREAM_URL = "https://vk.com/nevabasket"
MSK = ZoneInfo("Europe/Moscow")


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as state_file:
            state = json.load(state_file)
    except (OSError, ValueError):
        return {"posted": {}}
    state.setdefault("posted", {})
    return state


def save_state(state):
    temporary = STATE_FILE + ".tmp"
    with open(temporary, "w", encoding="utf-8") as state_file:
        json.dump(state, state_file, ensure_ascii=False, indent=2, sort_keys=True)
        state_file.write("\n")
    os.replace(temporary, STATE_FILE)


def fetch_games(logger):
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(API_URL, headers={"User-Agent": "lets-play-basketball/1.0"})
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except Exception as error:
            last_error = error
            if attempt < 2:
                time.sleep(2 ** attempt)
    logger.error(f"Не удалось получить календарь: {last_error}")
    return []


def game_datetime(game):
    try:
        game_date = datetime.strptime(game["GameDate"], "%d.%m.%Y").date()
        clock = game.get("GameTimeMsk") or game.get("GameTime") or "00:00"
        hour, minute = (int(part) for part in clock.split(":")[:2])
        return datetime(game_date.year, game_date.month, game_date.day, hour, minute, tzinfo=MSK)
    except (KeyError, ValueError, TypeError):
        return None


def is_team_game(game):
    return game.get("TeamAid") == TEAM_ID or game.get("TeamBid") == TEAM_ID


def game_status(game):
    try:
        return int(game.get("GameStatus") or 0)
    except (TypeError, ValueError):
        return 0


def auto_mode(now):
    if now.isoweekday() == 2:
        return "pre"
    if now.isoweekday() == 1:
        return "result"
    return "none"


def team_score(game):
    if game.get("TeamAid") == TEAM_ID:
        return game.get("ScoreA") or 0, game.get("ScoreB") or 0
    return game.get("ScoreB") or 0, game.get("ScoreA") or 0


def opponent_name(game):
    if game.get("TeamAid") == TEAM_ID:
        return game.get("TeamNameBru") or game.get("ShortTeamNameBru") or "Соперник"
    return game.get("TeamNameAru") or game.get("ShortTeamNameAru") or "Соперник"


def upcoming_weekend(now):
    days_to_saturday = (5 - now.isoweekday()) % 7
    saturday = (now + timedelta(days=days_to_saturday)).date()
    return saturday, saturday + timedelta(days=1)


def select_pre_games(games, state, now):
    saturday, sunday = upcoming_weekend(now)
    posted = state["posted"]
    selected = []
    for game in games:
        game_id = game.get("GameID")
        start = game_datetime(game)
        if not is_team_game(game) or game_status(game) != 0 or start is None:
            continue
        if not (saturday <= start.date() <= sunday):
            continue
        if f"pre:{game_id}" in posted:
            continue
        selected.append(game)
    return sorted(selected, key=game_datetime)


def select_day_games(games, state, now):
    posted = state["posted"]
    today = now.date()
    selected = []
    for game in games:
        game_id = game.get("GameID")
        start = game_datetime(game)
        if not is_team_game(game) or game_status(game) != 0 or start is None:
            continue
        if start.date() != today:
            continue
        if f"day:{game_id}" in posted:
            continue
        selected.append(game)
    return sorted(selected, key=game_datetime)


def select_result_games(games, state):
    posted = state["posted"]
    selected = []
    for game in games:
        game_id = game.get("GameID")
        if not is_team_game(game) or game_status(game) != 1:
            continue
        if f"pre:{game_id}" not in posted or f"result:{game_id}" in posted:
            continue
        if not (game.get("ScoreA") or 0) and not (game.get("ScoreB") or 0):
            continue
        selected.append(game)
    return sorted(selected, key=game_datetime)


def format_pre_message(games):
    lines = ["🏀 Ближайшие игры команды «Авито» в НБЛ:", ""]
    for game in games:
        when = game.get("DisplayDateTimeMsk")
        if not when:
            start = game_datetime(game)
            when = start.strftime("%a, %d.%m %H:%M мск") if start else game.get("GameDate", "")
        lines.append(f"• {when} — {game.get('TeamNameAru')} — {game.get('TeamNameBru')}")
        arena = (game.get("ArenaRu") or "").strip()
        if arena:
            lines.append(f"  📍 {arena}")
        lines.append(f"  https://neva-basket.ru/game/?gameId={game['GameID']}&compId={COMP_ID}")
        lines.append("")
    lines.append(f"Трансляция: {STREAM_URL}")
    lines.append("")
    lines.append("Приходите поболеть за «Авито»! Будем рады видеть вас на трибунах.")
    return "\n".join(lines)


def format_day_message(games):
    lines = ["🏀 Сегодня играем!", ""]
    for game in games:
        when = game.get("DisplayDateTimeMsk")
        if not when:
            start = game_datetime(game)
            when = start.strftime("%a, %d.%m %H:%M мск") if start else game.get("GameDate", "")
        lines.append(f"• {when} — {game.get('TeamNameAru')} — {game.get('TeamNameBru')}")
        arena = (game.get("ArenaRu") or "").strip()
        if arena:
            lines.append(f"  📍 {arena}")
        lines.append(f"  https://neva-basket.ru/game/?gameId={game['GameID']}&compId={COMP_ID}")
        lines.append("")
    lines.append(f"Трансляция: {STREAM_URL}")
    lines.append("")
    lines.append("Приходите поддержать «Авито»! Будем рады видеть вас на трибунах.")
    return "\n".join(lines)


def format_result_message(games):
    lines = ["🏀 Результаты наших игр:", ""]
    for game in games:
        ours, theirs = team_score(game)
        if ours > theirs:
            outcome = "Победа"
        elif ours < theirs:
            outcome = "Поражение"
        else:
            outcome = "Ничья"
        lines.append(f"• {game.get('GameDate')} — {opponent_name(game)} {theirs}:{ours} — {outcome}")
    return "\n".join(lines)


async def run(mode, dry_run):
    bot = TelegramBotBase(LOG_FILE)
    logger = bot.logger
    state = load_state()
    games = fetch_games(logger)
    if not games:
        return 1

    now = datetime.now(MSK)
    if mode == "auto":
        mode = auto_mode(now)
    if mode == "none":
        logger.info("Сегодня нет запланированных постов по играм")
        return 0

    phases = ["pre", "result"] if mode == "all" else [mode]
    initialized = dry_run
    failed = False

    for phase in phases:
        if phase == "pre":
            selected = select_pre_games(games, state, now)
            message = format_pre_message(selected) if selected else ""
        elif phase == "day":
            selected = select_day_games(games, state, now)
            message = format_day_message(selected) if selected else ""
        else:
            selected = select_result_games(games, state)
            message = format_result_message(selected) if selected else ""

        if not selected:
            logger.info(f"Новых игр для фазы {phase} нет")
            continue

        logger.info(f"Найдено игр для фазы {phase}: {len(selected)}")
        if dry_run:
            print(message)
            continue

        if not initialized:
            initialized = await bot.initialize_bot()
            if not initialized:
                return 1

        if not await bot.send_message(message):
            failed = True
            continue

        for game in selected:
            state["posted"][f"{phase}:{game['GameID']}"] = datetime.now(MSK).isoformat()
        save_state(state)

    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["auto", "pre", "day", "result", "all"], default="auto")
    parser.add_argument("--dry-run", action="store_true")
    arguments = parser.parse_args()
    raise SystemExit(asyncio.run(run(arguments.mode, arguments.dry_run)))


if __name__ == "__main__":
    main()
