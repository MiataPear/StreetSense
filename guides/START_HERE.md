# StreetSense – Start here (everyone reads this first)

You do **not** need to know how to build this already. Each of us builds **one part, alone**, with Claude as a tutor that explains every step. You never have to wait for anyone else until the joining-up days at the end.

| Person | Your guide | Your part |
|---|---|---|
| Lê Đăng Doanh | [`DOANH.md`](DOANH.md) | Server, alerts, dashboard, queue simulator, joining everything up |
| Nguyễn Quỳnh Trâm | [`TRAM.md`](TRAM.md) | Vehicle counter (camera + Python on a laptop) |
| Nguyễn Gia Hiển | [`HIEN.md`](HIEN.md) | Air-quality box (ESP32 + dust sensor + temperature/humidity sensor) |

## How we stay independent

1. **One agreed message format.** Every part sends the same small JSON "records", defined in [`common/records.md`](../common/records.md). As long as you follow it, your part will plug into the others later. **Never change it without telling the group.**
2. **A fake server for testing.** Until the real server is ready, send your records to the *mock receiver* (`tools/mock_server.py`). It checks your records exactly like the real server will and tells you `accepted` / `duplicate` / `rejected` with a reason.
3. **Your own folder.** Trâm only edits `vision/`, Hiển only edits `firmware/`, Doanh edits `server/`, `tools/`, `tests/`. Nobody edits someone else's folder, so we never overwrite each other.
4. **Your own test log.** Write your results in `report/logs/<your name>.md` (e.g. `report/logs/tram.md`). Doanh merges them into the final report.
5. **To-do list:** [`StreetSense_ToDo.xlsx`](../StreetSense_ToDo.xlsx) in the project folder. Set your task's **Status** to *Doing* when you start and *Done* when the "✓" check is true, then commit it with your work.

## The only days we need each other

| Date | Who | What |
|---|---|---|
| Mon 14 Dec | everyone | Lab 5: each person shows their own part working on its own |
| Thu 17 Dec | Doanh + Trâm (30 min) | Trâm points her counter at the real server instead of the mock |
| Fri 18 Dec | Doanh + Hiển (1–2 h) | Hiển's ESP32 sends to the real server |
| Sat 19 – Sun 20 Dec | everyone | System tests, then Lab 6 on Mon 21 Dec |

## One-time setup (about 45 minutes)

1. **Install** (tick "Add to PATH" when asked):
   - Python 3.11 – <https://www.python.org/downloads/>
   - VS Code – <https://code.visualstudio.com/>
   - GitHub Desktop – <https://desktop.github.com/> (easier than Git commands)
   - The **Claude desktop app** – use the **Code** tab, so Claude can create files and run commands in your project folder for you.
2. **Make a GitHub account** if you don't have one, and send your username to Doanh. Doanh invites you to the private repo.
3. **Get the project:** accept Doanh's invitation email from GitHub, then GitHub Desktop → *File → Clone repository* → pick `MiataPear/StreetSense` (<https://github.com/MiataPear/StreetSense>) → choose a folder such as `Documents\StreetSense`.
4. **Open the project in Claude:** Claude desktop app → **Code** tab → choose the `StreetSense` folder.
5. **Paste the first prompt from your own guide.** Claude will set up Python for you and explain each step.

## Saving and sharing your work (every day you work)

In GitHub Desktop:
1. Click **Fetch origin** / **Pull** first (gets everyone else's work).
2. Check the changed files on the left are only in **your** folder (and your log file).
3. Write a short summary like `vision: counts by direction` → **Commit to main** → **Push origin**.

If GitHub Desktop says there is a *conflict*, don't guess: ask Claude ("GitHub Desktop shows a conflict in X, help me") or ask Doanh.

## Rules for working with Claude

- **Start every chat with your guide's prefix** so Claude knows the project.
- **One task per chat.** When a task is done, start a new chat for the next one.
- **Ask "why?"** whenever you don't understand. At the demo you must explain your part yourself.
- **Check the "✓" yourself** before setting your task to Done in the to-do list.
- **Never paste passwords** (Wi-Fi, accounts) into code or chat. Claude will show you where secrets go (a file that is not uploaded to GitHub).
- We declare AI use in the report (the RSD already has an AI-use table). Note in your log which tasks Claude helped with and how you checked them.
