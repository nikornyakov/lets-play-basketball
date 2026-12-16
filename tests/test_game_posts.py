from datetime import datetime
from zoneinfo import ZoneInfo

from game_posts import auto_mode, format_day_message, select_day_games, select_pre_games

MSK = ZoneInfo("Europe/Moscow")


def make_game(
    game_id=1126636,
    game_date="05.12.2026",
    game_time="14:40",
    status=0,
    team_aid=42473,
    team_bid=1,
    team_a="Авито",
    team_b="Купчинский Олимп 2010",
):
    return {
        "GameID": game_id,
        "GameDate": game_date,
        "GameTimeMsk": game_time,
        "GameStatus": status,
        "TeamAid": team_aid,
        "TeamBid": team_bid,
        "TeamNameAru": team_a,
        "TeamNameBru": team_b,
        "ArenaRu": "BasketHall. 1 корт",
        "DisplayDateTimeMsk": f"{game_date} {game_time}",
    }


def test_auto_mode_pre_on_tuesday():
    assert auto_mode(datetime(2026, 12, 8, 12, 0, tzinfo=MSK)) == "pre"


def test_auto_mode_result_on_monday():
    assert auto_mode(datetime(2026, 12, 7, 9, 0, tzinfo=MSK)) == "result"


def test_auto_mode_none_on_other_days():
    assert auto_mode(datetime(2026, 12, 9, 12, 0, tzinfo=MSK)) == "none"


def test_select_day_games_only_today():
    now = datetime(2026, 12, 5, 9, 0, tzinfo=MSK)
    games = [
        make_game(),
        make_game(game_id=2, game_date="06.12.2026"),
        make_game(game_id=3, status=1),
        make_game(game_id=4, team_aid=2, team_bid=3),
    ]

    selected = select_day_games(games, {"posted": {}}, now)

    assert [game["GameID"] for game in selected] == [1126636]


def test_select_day_games_skips_posted():
    now = datetime(2026, 12, 5, 9, 0, tzinfo=MSK)
    state = {"posted": {"day:1126636": "2026-12-05T09:00:00+03:00"}}

    assert select_day_games([make_game()], state, now) == []


def test_select_pre_games_includes_weekday_within_7_days():
    now = datetime(2026, 12, 8, 12, 0, tzinfo=MSK)  # вторник
    games = [
        make_game(game_id=10, game_date="10.12.2026", game_time="20:00"),  # четверг
        make_game(game_id=11, game_date="12.12.2026", game_time="14:00"),  # суббота
        make_game(game_id=12, game_date="16.12.2026", game_time="14:00"),  # за окном 7 дней
    ]

    selected = select_pre_games(games, {"posted": {}}, now)

    assert [game["GameID"] for game in selected] == [10, 11]


def test_select_pre_games_skips_posted_and_filters_games():
    now = datetime(2026, 12, 8, 12, 0, tzinfo=MSK)
    games = [
        make_game(game_id=10, game_date="10.12.2026"),
        make_game(game_id=11, game_date="11.12.2026", status=1),
        make_game(game_id=12, game_date="12.12.2026", team_aid=2, team_bid=3),
        make_game(game_id=13, game_date="13.12.2026"),
    ]
    state = {"posted": {"pre:10": "2026-12-08T12:00:00+03:00"}}

    selected = select_pre_games(games, state, now)

    assert [game["GameID"] for game in selected] == [13]


def test_format_day_message():
    message = format_day_message([make_game()])

    assert "Сегодня играем" in message
    assert "05.12.2026 14:40" in message
    assert "Авито" in message
    assert "Купчинский Олимп 2010" in message
    assert "BasketHall. 1 корт" in message
    assert "https://neva-basket.ru/game/?gameId=1126636&compId=151600" in message
    assert "https://vk.com/nevabasket" in message
