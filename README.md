# Herinneringen — demo app

[![CI](https://github.com/USER/reminders-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/USER/reminders-demo/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Een eenvoudige Flask-demo voor het opslaan van persoonlijke herinneringen
(teksten, optionele datum/tijd en tag). Gebouwd met **DevSecOps-defaults**
toegepast vanaf dag één: parameterized SQL, gezouten wachtwoord-hashing
(pbkdf2:sha256), CSRF-tokens, strikte Content-Security-Policy, secure
session cookies, per-user authorisatie, en een test-suite die de belangrijkste
misbruikscenario's afdekt.

> **Tip:** vervang in de badges-URL hierboven `USER` door je GitHub-username
> nadat je de repo gepusht hebt.

## Features

- Registreren + inloggen (wachtwoord gehashed, gezouten, timing-safe check)
- Herinneringen toevoegen, bewerken, verwijderen, zoeken
- Optioneel datum/tijd-veld en tag/categorie per herinnering
- Filteren op zoekterm én tag
- Per-user data — niemand ziet de herinneringen van een ander
- Server-side gerenderde HTML, geen JS-framework nodig

## Quick start (lokaal)

**Windows — één dubbelklik:** `start.bat`

**macOS / Linux:** `./start.sh`

**Handmatig:**
```bash
pip install -r requirements.txt
python app.py
# open http://127.0.0.1:5000
```

De eerste keer dat je start, wordt `reminders.db` naast `app.py` aangemaakt
aan de hand van `schema.sql`.

## Publiceren op GitHub

Dubbelklik op Windows `publish.bat` — die doet:

1. `git init` (eenmalig)
2. `git add` + `git commit`
3. `gh repo create reminders-demo --public --push`

Vereist: [Git](https://git-scm.com/download/win) en
[GitHub CLI](https://cli.github.com/) (`gh auth login` eenmaal). Configureer je
git identiteit eenmalig als je dat nog niet deed:

```
git config --global user.name  "Rick Hamelink"
git config --global user.email "rick@3n.nl"
```

## Environment variables

| Variable | Default | Doel |
|----------|---------|------|
| `SECRET_KEY` | random per start | **Zet in productie vast**, anders verlopen sessies bij een restart |
| `DATABASE_PATH` | `./reminders.db` | Pad naar het SQLite-bestand |
| `SESSION_COOKIE_SECURE` | `0` | Zet op `1` als je achter HTTPS draait |
| `FLASK_DEBUG` | `0` | **Nooit `1`** in productie |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Listen-adres |

## Tests

```bash
python -m pytest tests/ -v
```

17 tests dekken: auth flows, CRUD, search, tag-filter, IDOR (cross-user),
CSRF-afdwinging, input validatie, XSS-escaping en de aanwezigheid van
security-headers.

CI draait ze bij elke push/PR op Python 3.10, 3.11 en 3.12,
plus `ruff` linting, `pip-audit` (CVE-scan op dependencies) en `bandit`
(SAST op de broncode). Zie `.github/workflows/ci.yml`.

## Security baseline — wat er aan bescherming inzit

| Dreiging (OWASP) | Maatregel | Waar |
|---|---|---|
| A01 Broken Access Control | Elke query filtert op `user_id`; edit/delete geven 404 voor andermans rijen | `app.py` alle reminders-routes |
| A02 Cryptographic Failures | `generate_password_hash` (pbkdf2:sha256, per-user salt); timing-safe compare | `login` / `register` |
| A03 Injection | Uitsluitend parameterized queries; Jinja2 auto-escape | overal |
| A04 Insecure Design | Threat-model in `schema.sql` header (data classification), abuse cases in tests | schema + tests |
| A05 Security Misconfiguration | Strikte CSP (geen inline JS/CSS), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`, secure cookies | `_security_headers` |
| A06 Vulnerable Components | Dependencies gepind; Dependabot + `pip-audit` in CI | `requirements.txt`, `.github/` |
| A07 Identification & Auth | Session rotation bij login, `HttpOnly`, `SameSite=Lax` | `login` view |
| A08 Software & Data Integrity | Versies gepind, CI runt bandit SAST | overal |
| CSRF | Token per sessie, `secrets.compare_digest` verify op elke POST | `verify_csrf` |
| Username enumeration | Dummy hash check bij onbekende user | `login` view |

## Wat er **niet** in zit (uit scope voor een demo, productie-checklist)

- Rate limiting / brute-force bescherming (`flask-limiter`)
- Multi-factor authenticatie
- Wachtwoord-reset flow + e-mailverificatie
- Audit-log (nu alleen INFO-level applicatielog)
- Daadwerkelijke herinnering-notificaties (cron/worker + e-mail/push)
- Backup/encryption at rest voor de SQLite-file
- HTTPS/TLS-terminatie (achter nginx of gelijkwaardig)
- SBOM + supply-chain signing (zou in release-pipeline zitten)

## Projectstructuur

```
reminders-app/
├── app.py                    # Flask app factory + alle routes
├── schema.sql                # SQLite schema + data classification
├── requirements.txt          # Gepind op exacte versies
├── pyproject.toml            # ruff + pytest config
├── start.bat / start.sh      # Lokale starter
├── publish.bat               # GitHub publisher (git + gh)
├── LICENSE                   # MIT
├── .gitignore
├── .github/
│   ├── workflows/ci.yml      # pytest (3.10/3.11/3.12) + ruff + pip-audit + bandit
│   └── dependabot.yml        # wekelijkse dependency updates
├── templates/                # Jinja2: base, login, register, reminders, edit, error
├── static/                   # app.js, style.css (CSP-compatibel)
└── tests/                    # conftest.py + 17 Given/When/Then tests
```

## Licentie

MIT — zie `LICENSE`.
