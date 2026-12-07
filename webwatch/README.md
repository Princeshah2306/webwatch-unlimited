# WebWatch Unlimited
Personal, trusted-user website monitoring prototype. No software subscription or monitor count cap.

Install Python 3, then run `pip install -r requirements.txt` and `python app.py`. Open http://127.0.0.1:8080.

For 24/7 use, keep an existing computer running, or deploy on a persistent Linux VM. Free VM availability is not guaranteed. Set WATCH_PASSWORD to a strong password, keep the app bound to localhost and use an authenticated HTTPS reverse proxy or private VPN for remote access. Do not expose this app to untrusted users: arbitrary URL fetching can access internal services. Keep the SQLite database on persistent storage. Use systemd or another process supervisor to restart the app. No hosting account has been created.

Static HTML monitoring with optional CSS selectors, 5-second minimum requested interval, sequential checks, history, pause/resume, manual checks and browser notifications while dashboard is open (HTTPS or localhost required). JavaScript-rendered websites, visual selection, closed-browser push and highlighted diffs are not implemented. Respect site terms and rate limits. History grows with usage. Actual check timing depends on server and network. No guarantee of continuous free cloud hosting.
