import argparse
import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from bot_base import TelegramBotBase

MSK = ZoneInfo("Europe/Moscow")
POLL_MODES = {
    "poll-monday": (1, "понедельник"),
    "poll-thursday": (4, "четверг"),
}
REMINDER_MODES = {
    "reminder-monday": 1,
    "reminder-thursday": 4,
}
SCHEDULE_MODES = tuple(sorted(set(POLL_MODES) | set(REMINDER_MODES)))
AUTO_MODES = {
    7: "poll-monday",
    3: "poll-thursday",
    1: "reminder-monday",
    4: "reminder-thursday",
}


def msk_now(now=None):
    if now is None:
        return datetime.now(MSK)
    if now.tzinfo is None:
        return now.replace(tzinfo=MSK)
    return now.astimezone(MSK)


def resolve_mode(mode=None, now=None):
    if mode in SCHEDULE_MODES:
        return mode
    if mode in (None, "auto"):
        return AUTO_MODES.get(msk_now(now).isoweekday(), "none")
    return "none"


def target_date(mode, now=None):
    current = msk_now(now)
    if mode in POLL_MODES:
        target_weekday = POLL_MODES[mode][0]
    elif mode in REMINDER_MODES:
        target_weekday = REMINDER_MODES[mode]
    else:
        return current.date()
    days_ahead = (target_weekday - current.isoweekday()) % 7
    if days_ahead > 3:
        days_ahead -= 7
    return current.date() + timedelta(days=days_ahead)


async def send_welcome_message(bot_instance):
    """Функция отправки приветственного сообщения"""
    welcome_text = """
🏀 *Добро пожаловать в нашу баскетбольную команду!*

Приветствуем тебя в нашем чате! Мы рады видеть нового игрока в нашей дружной компании.

*📅 НАШИ ТРЕНИРОВКИ:*

• **ПОНЕДЕЛЬНИК**: 19:00-20:30
• **Четверг**: 19:00-20:30

*💡 МЕСТО ПРОВЕДЕНИЯ:*
"Basket Hall" 
ул. Салова, 57 корпус 5

*💡 ЧТО НУЖНО ДЛЯ ТРЕНИРОВКИ:*
• Спортивная форма
• Кроссовки (не оставляющие следов на паркете)
• Вода
• Отличное настроение!

Не стесняйся задавать вопросы и активно участвовать в жизни команды. Удачи на площадке! 🏀
        """
    
    success = await bot_instance.send_message(welcome_text, parse_mode='Markdown')
    if success:
        bot_instance.logger.info("Приветственное сообщение отправлено")
    return success


async def send_simple_poll(mode=None, now=None):
    """Упрощенная функция отправки опроса"""
    bot_instance = TelegramBotBase("simple_bot.log")
    resolved_mode = resolve_mode(mode, now)

    if resolved_mode not in POLL_MODES:
        bot_instance.logger.info(f"Опрос для режима {resolved_mode} не требуется")
        return False

    _, training_day = POLL_MODES[resolved_mode]
    training_date = target_date(resolved_mode, now).strftime("%d.%m.%Y")
    question = f"Баскетбол в {training_day} ({training_date}) 🏀"
    options = ["✅ Буду", "❌ Не смогу", "🤔 Еще не знаю", "⏰ Планирую опоздать"]
    poll_message = f"Тренировка в {training_day} ({training_date}) с 19:00 до 20:30. Кто будет?"

    if not await bot_instance.initialize_bot():
        return False

    success = await bot_instance.send_poll(
        question=question,
        options=options,
        is_anonymous=False,
        allows_multiple_answers=False
    )

    if success:
        reminder = """
        💡 Место проведения: Basket Hall 
        по адресу ул. Салова, 57 корпус 5.
        """
        
        await bot_instance.send_message(poll_message + reminder)
        bot_instance.logger.info("Опрос успешно отправлен")

    return success


async def send_training_reminder(mode=None, now=None):
    """Функция отправки напоминания о тренировке"""
    bot_instance = TelegramBotBase("simple_bot.log")
    resolved_mode = resolve_mode(mode, now)

    if resolved_mode not in REMINDER_MODES:
        bot_instance.logger.info(f"Напоминание для режима {resolved_mode} не требуется")
        return False

    current = msk_now(now)
    target = target_date(resolved_mode, now)
    training_day = "сегодня" if current.date() == target else target.strftime("%d.%m.%Y")
    training_time = "19:00-20:30"

    if not await bot_instance.initialize_bot():
        return False

    reminder = f"""
⏰ Напоминание
Тренировка {training_day} в {training_time}! 

Не забудьте:
• Спортивную форму
• Кроссовки
• Воду
• Хорошее настроение!

По прибытию на ресепшене узнайте номер зала и раздевалки.
        """
    
    success = await bot_instance.send_message(reminder)
    
    if success:
        bot_instance.logger.info("Напоминание о тренировке отправлено")
    
    return success


async def send_manual_welcome():
    """Функция для ручной отправки приветственного сообщения"""
    bot_instance = TelegramBotBase("simple_bot.log")
    
    if not await bot_instance.initialize_bot():
        return False
    
    success = await send_welcome_message(bot_instance)
    return success


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("command", nargs="?", choices=["welcome"])
    parser.add_argument("--mode", default="auto", choices=["auto", *SCHEDULE_MODES])
    return parser.parse_args(argv)


async def main(argv=None):
    """Основная асинхронная функция"""
    args = parse_args(argv)
    logger = logging.getLogger(__name__)
    logger.info("=" * 50)
    logger.info("Запуск упрощенной версии бота")
    logger.info("=" * 50)

    if args.command == "welcome":
        success = await send_manual_welcome()
        if success:
            logger.info("Приветственное сообщение отправлено успешно!")
        else:
            logger.info("Приветственное сообщение не было отправлено")

    else:
        resolved_mode = resolve_mode(args.mode)
        logger.info(f"Режим: {resolved_mode}")
        if resolved_mode in POLL_MODES:
            success = await send_simple_poll(resolved_mode)
            if success:
                logger.info("Опрос отправлен успешно!")
            else:
                logger.info("Опрос не был отправлен")

        elif resolved_mode in REMINDER_MODES:
            success = await send_training_reminder(resolved_mode)
            if success:
                logger.info("Напоминание отправлено успешно!")
            else:
                logger.info("Напоминание не было отправлено")

        else:
            logger.info("Сегодня не день для опросов или напоминаний")

    logger.info("Завершение работы")
    logger.info("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
