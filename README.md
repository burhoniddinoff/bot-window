# Bot window

A Windows app that shows who writes to your Telegram bot and lets you answer as the bot. People are on the left, the
conversation is on the right, and what you type goes out in the bot's name.

<img src="docs/rasm/suhbat.png" width="860" alt="Bot window: the list of people on the left, the conversation with one of them on the right, and the reply field at the bottom">

**[Download for Windows](https://github.com/burhoniddinoff/bot-window/releases/latest)** · The app is in Uzbek ·
[O'zbekcha qo'llanma](README.uz.md) · [Technical notes, in Uzbek](docs/TEXNIK.md)

<img src="docs/rasm/qidiruv.gif" width="760" alt="A word is typed into the search field, a found message is clicked, and the conversation opens at that message">

*The names and messages in the pictures are samples.*

## What it can do

- **Conversations:** private chats and basic groups with text, photos, video, voice messages, files and buttons.
- **Replies as the bot:** formatted text, files up to 2 GB, voice messages, round videos, polls and stickers. Messages can be
  edited and deleted, and frequent replies can be saved.
- **Unanswered chats:** a separate list of people the bot did not answer within a minute, with an alert if you want one.
- **Watch words:** a chat that contains one of your words, such as "payment", goes to its own list.
- **Profiles:** click a person's photo or name to see their details, their activity by week and the files in the chat.
- **Downloads:** files go to `Downloads\Bot oynasi`, with progress, speed and a cancel button.
- **Search** in names, usernames, notes and the text of all messages.
- **Statistics:** new people, messages by day and hour, and who writes the most.
- **Order:** unread counters, pinned and archived chats, folders, notes, and the keyboard shortcuts of Telegram Desktop.
- **Moving to another computer:** all conversations of a bot can be saved to one file. Click that file on the other computer, in
  Telegram or in a folder: the app opens and shows the bots inside, and the old messages do not have to be read again.

<img src="docs/rasm/statistika.png" width="860" alt="Statistics page: new people, people who wrote, incoming messages, the bot's answers, and a chart by day">

<img src="docs/rasm/profil.png" width="760" alt="A person's profile: photo, name, buttons and details, then the number of messages, activity by week, and counts of photos, files, voice messages and links">

## Install

Windows 10 or 11, 64-bit. Python is already inside.

1. Download the zip from [Releases](https://github.com/burhoniddinoff/bot-window/releases/latest). Before unpacking, right-click it,
   choose **Properties**, tick **Unblock** and press OK: the app is not code-signed.
2. Get your own `api_id` and `api_hash` at [my.telegram.org](https://my.telegram.org) → API development tools. Write them into a
   text file named `api.txt` and put it into the `kod` folder:

   ```
   api_id: 1234567
   api_hash: 0123456789abcdef0123456789abcdef
   ```

3. Open `Bot oynasi.exe` and enter the token of your bot from @BotFather.

## Good to know

- Your bot keeps working as before. The app joins it as a separate session and does not touch its settings.
- Old messages are read once, at about 100 per second, and the running bot does not slow down. Messages older than about two years
  may arrive at only two per second: there Telegram's limit is shared with the bot, so the app is slow on purpose.
- It works only with bots whose token you have. Supergroups and channels are not shown.
- Telegram does not tell bots who is online or who has read a message, so the app cannot show it either.

## Privacy

Everything stays on your computer, in `%USERPROFILE%\BotOyna`. The token is not saved, and the internal server answers only the
app's own window. People wrote these messages to your bot in private, so treat them that way. The same goes for a history file: it
holds the conversations, but never the token or the sign-in.

## Build it yourself

You need Windows and Python 3.13 with `telethon`, `aiohttp` and `cryptg`.

```
python -X utf8 yig.py --toliq                              # builds the "Bot oynasi" folder
python -X utf8 sinov\fayl_sinov.py <an empty folder>       # one of 26 test files, 1,058 checks in total
```

The window is written in C# with WebView2 and is compiled with the `csc.exe` that comes with Windows. The tests use sample data
and never connect to Telegram.

## Licence

[MIT](LICENSE). The bundled libraries keep their own licences, which are in the `litsenziyalar` folder of the app. This is an
independent project and is not affiliated with Telegram.
