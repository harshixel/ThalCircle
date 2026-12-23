# ThalCircle (hackathon demo)

Arranges blood donors before each thalassemia transfusion. All demo data is fictional.
Blood banks do all screening and matching; the app only books and reminds donors.

## Run it (needs Python 3.10+)

The website is already built, so Node is not needed for this.

    cd backend
    python -m venv venv
    venv\Scripts\activate            (Windows)
    source venv/bin/activate         (Mac or Linux)
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py seed            (erases data and loads the demo)
    python manage.py runserver

Open http://127.0.0.1:8000

## Demo accounts (password: demo12345)

coordinator, family, bank1, bank2, donor1 to donor6

## 3-minute demo

Use a separate tab for each account.
1. family: pick a date about 5 days ahead, 2 units, "Book donors" (amber).
2. donor1 and donor2: "Yes, I will come" (green).
3. donor1: "Cancel my booking". donor3 is invited as backup (amber).
4. donor3: accept (green).
5. coordinator: press +24 h until a reconfirm message appears. If a donor
   does not reconfirm in time, a backup is invited.
6. bank1: set B+ stock to 1. Eligible unbooked donors get a shortage alert.
7. Run `python manage.py seed` to start again.

## Telegram (optional)

1. In Telegram, message @BotFather, send /newbot and copy the token.
2. In BOTH terminals set it (never commit it to GitHub):
   - PowerShell:  $env:TELEGRAM_BOT_TOKEN="your-token"
   - Mac/Linux:   export TELEGRAM_BOT_TOKEN="your-token"
3. Terminal 1: python manage.py runserver
   Terminal 2: python manage.py telegram_bot
4. Log in as a donor and send the /start code shown under the Inbox to your bot.
   Running seed again changes the codes.

## Change the frontend (needs Node 20+)

    cd frontend
    npm install
    npm run dev       (live preview at http://localhost:5173, keep Django running)
    npm run build     (updates the site that Django serves)

## Tests

    cd backend
    python manage.py test core

## Limits of this demo

- Time-based rules run when a page loads or when you simulate time, not in the background.
- Django debug server and a demo secret key: do not put it online as it is.
- No OTP, HTTPS, SMS, WhatsApp or IVR yet (planned).
- New accounts are not placed on the map.
- The map needs an internet connection.
