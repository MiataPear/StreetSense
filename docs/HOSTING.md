# Hosting the server on Render + Neon (free)

This puts the StreetSense server on the internet with a **fixed https address**, so your laptop can be off and Hiển enters the address in the ESP32 only once.

- **Render** runs the server (the program). Free plan.
- **Neon** keeps the data (a Postgres database). Free plan. Render's free plan deletes files on every restart, so the SQLite file cannot be used there.
- **UptimeRobot** (or cron-job.org) opens one page every 5 minutes. Render's free plan sleeps after 15 minutes without visits; the ping keeps it awake, so the "unit offline" alert still works when the box is silent.

The laptop set-up (SQLite + `tools/https_tunnel.py`) keeps working as a backup. Nothing changes there.

You create the three accounts yourself. Never put the Neon connection string or the admin password in a file that git tracks.

---

## 1. Neon: the database (about 5 minutes)

1. Sign up at neon.tech (a GitHub or Google login is fine).
2. Create a project:
   - name: `streetsense`
   - Postgres version: the default
   - region: **AWS Asia Pacific (Singapore)** (closest to Render's Singapore region and to Hanoi)
3. On the project dashboard click **Connect**. Copy the connection string. It looks like
   `postgresql://user:password@ep-something-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`
   This is a password: keep it private.

## 2. Render: the server (about 10 minutes)

1. Sign up at render.com with your GitHub account (MiataPear).
2. When Render asks which repositories it may see, choose **Only select repositories** and pick **MiataPear/StreetSense**. Never the course repo.
3. **New → Blueprint**, pick `MiataPear/StreetSense`. Render reads `render.yaml` and shows one web service, `streetsense`.
4. It asks for `DATABASE_URL`: paste the Neon connection string. Click **Apply**.
5. Wait for the first deploy (2-5 minutes). The service page shows the address, e.g. `https://streetsense.onrender.com` (Render may add letters if the name is taken).
6. Check: open `https://<your-address>/units` in a browser. You should see `{"units": []}`.
7. Your admin password: service → **Environment** → `STREETSENSE_ADMIN_PASSWORD` → reveal. You can change it there (Render restarts the service).

## 3. Register the station and es-01 (from the laptop, once)

The admin commands run on your laptop, pointed at the Neon database for that one command only. In PowerShell, in the project folder:

```powershell
$env:DATABASE_URL = "<paste the Neon connection string>"
python -m server.admin demo-setup
python -m server.admin list
Remove-Item Env:DATABASE_URL
```

`demo-setup` creates the station and `es-01` and writes the es-01 credential into your laptop's `.env` (as before). Change the placeholder station position later with `add-station` when the site is chosen.

Do **not** put `DATABASE_URL` into `.env`: then your laptop server would also use Neon.

After this, the es-01 credential in `.env` is the Render one, so `tools/fake_unit.py --server https://<your-address>` works. To use the laptop server again, run `python -m server.admin demo-setup` once without `DATABASE_URL`; it gives es-01 a new laptop credential.

## 4. Keep it awake (about 3 minutes)

1. Sign up at uptimerobot.com (free).
2. **New monitor**: type HTTP(s), URL `https://<your-address>/alerts/banner`, interval **5 minutes**.

Opening `/alerts/banner` also runs the offline check, so an "es-01 offline" alert opens even when no data arrives. It also e-mails you if the site goes down.

## 5. Try it with fake data

```powershell
python tools/fake_unit.py --server https://<your-address> --units es-01 --minutes 10
```

Then open `https://<your-address>/dashboard`. The first request after a sleep can take up to a minute; the fake unit keeps unsent records and sends them later.

## 6. Give es-01 to Hiển (task D7)

```powershell
$env:DATABASE_URL = "<Neon connection string>"
$env:STREETSENSE_PUBLIC_URL = "https://<your-address>"
python -m server.admin handover es-01
Remove-Item Env:DATABASE_URL, Env:STREETSENSE_PUBLIC_URL
```

This makes a new es-01 credential (the old one stops working) and writes the address and credential into `es-01_handover.secret` (git-ignored). Give that file to Hiển privately, then delete it. The address never changes, so he enters it once.

---

## Good to know

- **Deploys:** every push to `main` on MiataPear/StreetSense deploys automatically. If a deploy fails, the old version keeps running; the Render page shows the error log.
- **Admin login** works on the Render address (it is https). Five wrong passwords from one address block it for 10 minutes.
- **Free-plan limits:** they change, so check the current terms when you sign up. One always-on service fits Render's monthly free hours; our data (about 0.86 MB a day) fits Neon's free storage for a long time.
- **Go-live reset:** before the real deployment, delete the fake data. On Neon: project → **Branches** → reset, or ask Claude for a clean-up command. Then run step 3 and step 6 again.
- **Backup:** download a CSV from the dashboard (Trends → Download CSV) now and then.
- **Testing Postgres on the laptop:** `STREETSENSE_TEST_PG=1 python -m pytest -q` runs every test on a local Postgres (needs `pip install pgserver`).
