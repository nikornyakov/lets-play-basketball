import pytest
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock, Mock, patch

from simple_bot import resolve_mode, send_simple_poll, send_training_reminder, send_welcome_message

MSK = ZoneInfo("Europe/Moscow")


def make_bot(mock_bot_base_class):
    bot = AsyncMock()
    bot.logger = Mock()
    bot.initialize_bot.return_value = True
    bot.send_poll.return_value = True
    bot.send_message.return_value = True
    mock_bot_base_class.return_value = bot
    return bot


class TestModeResolution:
    def test_schedule_mode_wins_over_late_run(self):
        now = datetime(2026, 12, 3, 20, 4, tzinfo=MSK)

        assert resolve_mode("reminder-thursday", now) == "reminder-thursday"

    def test_auto_maps_wednesday_to_poll_thursday(self):
        now = datetime(2026, 12, 2, 22, 0, tzinfo=MSK)

        assert resolve_mode("auto", now) == "poll-thursday"

    def test_auto_maps_thursday_to_reminder_thursday(self):
        now = datetime(2026, 12, 3, 20, 4, tzinfo=MSK)

        assert resolve_mode("auto", now) == "reminder-thursday"

    def test_unknown_mode_is_none(self):
        assert resolve_mode("bogus") == "none"


class TestSimpleBot:
    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_welcome_message_success(self, mock_bot_base_class):
        bot = AsyncMock()
        bot.logger = Mock()
        bot.send_message.return_value = True
        mock_bot_base_class.return_value = bot

        result = await send_welcome_message(bot)

        assert result is True
        bot.send_message.assert_awaited_once()
        message_text = bot.send_message.call_args.args[0]
        assert bot.send_message.call_args.kwargs["parse_mode"] == "Markdown"
        assert "Добро пожаловать в нашу баскетбольную команду!" in message_text
        assert "НАШИ ТРЕНИРОВКИ:" in message_text
        assert "**ПОНЕДЕЛЬНИК**: 19:00-20:30" in message_text
        assert "**Четверг**: 19:00-20:30" in message_text

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_simple_poll_monday_target_date(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        now = datetime(2026, 12, 6, 22, 0, tzinfo=ZoneInfo("UTC"))

        result = await send_simple_poll("poll-monday", now)

        assert result is True
        bot.initialize_bot.assert_awaited_once()
        bot.send_poll.assert_awaited_once()
        bot.send_message.assert_awaited_once()
        question = bot.send_poll.call_args.kwargs["question"]
        assert "понедельник" in question
        assert "07.12.2026" in question
        assert bot.send_poll.call_args.kwargs["is_anonymous"] is False
        assert bot.send_poll.call_args.kwargs["allows_multiple_answers"] is False
        assert len(bot.send_poll.call_args.kwargs["options"]) == 4

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_simple_poll_remains_poll_when_delayed(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        now = datetime(2026, 12, 3, 20, 4, tzinfo=MSK)

        result = await send_simple_poll("poll-thursday", now)

        assert result is True
        question = bot.send_poll.call_args.kwargs["question"]
        assert "четверг" in question
        assert "03.12.2026" in question

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_simple_poll_wrong_mode(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)

        result = await send_simple_poll("reminder-thursday")

        assert result is False
        bot.initialize_bot.assert_not_awaited()
        bot.send_poll.assert_not_awaited()

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_simple_poll_initialization_failure(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        bot.initialize_bot.return_value = False

        result = await send_simple_poll("poll-thursday")

        assert result is False
        bot.send_poll.assert_not_awaited()
        bot.send_message.assert_not_awaited()

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_training_reminder_on_target_day(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        now = datetime(2026, 12, 3, 23, 4, tzinfo=MSK)

        result = await send_training_reminder("reminder-thursday", now)

        assert result is True
        bot.initialize_bot.assert_awaited_once()
        bot.send_message.assert_awaited_once()
        message_text = bot.send_message.call_args.args[0]
        assert "сегодня" in message_text
        assert "Тренировка" in message_text
        assert "Спортивную форму" in message_text

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_training_reminder_monday_at_0100(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        now = datetime(2026, 12, 7, 1, 0, tzinfo=MSK)

        result = await send_training_reminder("reminder-monday", now)

        assert result is True
        message_text = bot.send_message.call_args.args[0]
        assert "сегодня" in message_text

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_training_reminder_thursday_at_0100(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        now = datetime(2026, 12, 3, 1, 0, tzinfo=MSK)

        result = await send_training_reminder("reminder-thursday", now)

        assert result is True
        message_text = bot.send_message.call_args.args[0]
        assert "сегодня" in message_text

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_training_reminder_after_target_day(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        now = datetime(2026, 12, 4, 1, 0, tzinfo=MSK)

        result = await send_training_reminder("reminder-thursday", now)

        assert result is True
        message_text = bot.send_message.call_args.args[0]
        assert "03.12.2026" in message_text
        assert "сегодня" not in message_text

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_training_reminder_wrong_mode(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)

        result = await send_training_reminder("poll-thursday")

        assert result is False
        bot.initialize_bot.assert_not_awaited()
        bot.send_message.assert_not_awaited()

    @pytest.mark.asyncio
    @patch("simple_bot.TelegramBotBase")
    async def test_send_training_reminder_initialization_failure(self, mock_bot_base_class):
        bot = make_bot(mock_bot_base_class)
        bot.initialize_bot.return_value = False

        result = await send_training_reminder("reminder-thursday")

        assert result is False
        bot.send_message.assert_not_awaited()
