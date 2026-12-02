# Sherlock History Bot

Telegram bot that keeps a transparent, limited history of profile details and membership events it observes in chats where it is installed. It does not discover private membership, account creation dates, or historical usernames from Telegram.

## Features
- `/start` explains the bot and privacy limits.
- `/me` shows the caller's current Telegram profile and observations recorded by this bot.
- `/user <telegram_id>` shows only records previously observed by this bot in shared chats.
- Tracks username/name changes when a member sends a message, and join/leave events where Telegram delivers service updates and the bot has sufficient permissions.
- SQLite storage; no external profile scraping.

## Run
1. Create a bot with @BotFather and copy its token.
2. Set `BOT_TOKEN` as an environment variable (never commit it).
3. `pip install -r requirements.txt`
4. `python main.py`

For group membership events, add the bot to the group and grant appropriate admin permissions. Telegram's Bot API does not expose a person's account creation date or all chats they belong to. Historical changes before the bot observed them cannot be reconstructed.

## Privacy
Tell group members that the bot records profile fields and membership events visible to it. Restrict access to reports, protect the database, and honor deletion requests. Use only in chats where you have permission to deploy it.