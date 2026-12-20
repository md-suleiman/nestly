# Nestly

[Open Nestly](https://nestlypg.vercel.app) · [Source repository](https://github.com/md-suleiman/nestly)

Nestly is a Flask application for discovering student accommodation, comparing real room offers, requesting beds, arranging visits and managing stays. Owners record offline transactions. Nestly does not collect money.

## Run locally
Use Python 3.11 or newer. Development and testing used Python 3.14 on Windows. Open a terminal in this directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

Open http://127.0.0.1:5128. On Linux/macOS use `.venv/bin/python` in place of the Windows interpreter path. If the dependencies are already installed, `python app.py` is sufficient.

SQLite defaults to local fixture mode. Use only disposable records. First startup creates a signing key and nine fictional Bangalore properties. For production policy locally, use a fresh directory in NESTLY_DATA_DIR, set NESTLY_DEMO to 0 and supply the admin bootstrap variables privately before startup. Existing directories keep their database and signing key.

## Public portfolio and marketplace launch

Vercel defaults to a read-only portfolio while no genuine home is approved and visible. The first public home switches discovery and booking to the genuine marketplace automatically. Set `NESTLY_PORTFOLIO=0` and redeploy before opening permanently to customers, so a pause in approved supply cannot bring back the portfolio. Shared local logins and role switching stay disabled in hosted environments.

To reproduce this locally, set `NESTLY_DEMO=0`, `NESTLY_PORTFOLIO=1` and the private admin bootstrap variables with a fresh data directory, then run `python app.py`. Explore lists 15 fictional homes. Select **Request booking**, pick a bed and date, review the breakdown and accept the terms. Send the request for an automatic response and confirm from the receipt. **My bookings** shows references, history and cancellation. Save, compare, ask about meals or schedule a visit without creating an account.

**Account access.** Use the account icon to log in, sign up or list a property. Home, Explore PGs and Compare remain available before signing in. The comparison count appears after the first selection. A guest can return to saved properties and stays through My activity.

**Browse and compare.** Search by city, locality or name. Enter with a blank field opens all homes. Home and Explore share one Filters panel for budget, sharing, eligibility, amenities and distance. Reset clears the optional choices and keeps your search text. Apply filters opens the matching results. Nearby search asks for permission only on request. Budget links carry the chosen limit up to ₹10,000. Use Clear all to reset. The four Home previews draw from independent rankings. Top Rated starts at 4.0 and breaks ties by review count. Recommendations consider preferences, Trust Score, availability and relative move-in cost. Featured placement is separate.

**Manage a stay.** Pick a move-in date when selecting a bed. Checkout checks the offer and date again. An earlier date never filters a new search. Recently viewed, Saved and Compare remember room choices independently. A first visit explains the fictional catalogue even on a direct link. Guests see My activity after saving, asking a question, arranging a visit or requesting a bed. Signed-in users have a single account menu. Set visit times in IST and manage appointments under Enquiries.

**Catalogue data.** The 155 fixed entries in `portfolio_reviews.py` are independent of real reviews. Brook Lane Studios and Lakeview Nook have no meal service. Their catalogue score averages the four applicable categories equally. The five-category verified methodology below is unchanged. This update needs no new environment variables or database changes. Existing appointments without an explicit time retain the prior 16:00 IST value. Roll back by promoting the previous deployment after verifying the schema matches.

The portfolio uses its own feedback and stock photographs. See [photography sources](static/images/CREDITS.md). Visitor requests never contact people, reserve real beds or transfer money. A signed session holds a random key. Anonymous activity is stored separately in `portfolio_spaces`, with access limited to that browser session. Signing out or losing the cookie ends access. Inactive data expires after 30 days with cleanup on subsequent portfolio writes. Do not send sensitive information in enquiries.

## Local development only

On Home or Explore, choose **Simulate booking** on an illustrative property. Select a bed and date, continue as the demo student, review the cost and accept the terms. Send the simulated request. Switch to the simulated owner to accept it, switch back to confirm, then record check-in and checkout as the owner. Open **Simulated bookings** to return to the scenario. Anyone with access to the same browser session can continue it. Logout or loss of the session ends access.

This flow is entirely separate from shared training accounts. It creates no real hold, contact, payment, review or analytics event. Public simulations cannot use genuine beds. The **Real bookings only** filter excludes illustrative homes.

### Local fixture logins
| Role | Email | Password |
| --- | --- | --- |
| Student | student@nestly.example | Local preview key |
| PG owner | owner@nestly.example | Local preview key |
| Admin | admin@nestly.example | Local preview key |

A generated password for these local addresses is kept in the private preview.key under NESTLY_DATA_DIR (instance/ by default). Never distribute that key. Use local development to test fixtures and the shared workflow. Use production policy with a separate database to test genuine onboarding.

## Try the complete workflow

1. Register an owner. Add the address, photos, house rules and redacted proof of ownership or management authority. An administrator checks the private document, identity and contact independently before choosing **Confirm owner and email** and **Verify & activate**. Owners see requested corrections on their dashboard. Public contact requires explicit opt-in.
2. Open **Manage rooms & beds** in the owner dashboard. Add a numbered room, capacity, date, per-bed rent, deposit, one-time charges, policies and photos. Use individual bed controls for offline reservations, occupancy and maintenance.
3. Filter Explore by budget, sharing or availability. Choose the move-in date with the room. Compare up to three homes. Choose **Request booking** from a card, listing or comparison. You can also ask a question or request a visit.
4. Select a bed and move-in date and review first-month costs. Sign in or register as a student and return to the selected offer. Accept the terms and submit. The owner has 24 hours to accept or reject the request. Acceptance gives the student 48 hours to confirm. Eligible cancellations before check-in release the bed.
5. On arrival, the owner records check-in. Both users can inspect booking history, read notifications, download statements, and report disputes. Only the owner can record receipts and refunds. At departure, the owner checks the student out to release the bed.
6. Submit a redacted document for private administrator review. A booking never proves residency automatically. After approval, submit a stay review, ratings, deposit experience and resident photos. A second approved resident review is needed to publish a genuine Trust Score.

From Settings, open **Account recovery** and store a single-use code offline. **Forgot password?** requires this code and your email address. Issuing a replacement invalidates the prior code. Changing or resetting a password invalidates the code and other sessions. No email reset service is configured.

## Trust and verification
The five categories each contribute 20% of the final score. Food and safety average their four numeric subratings. Deposit transparency measures the percentage of verified deposit reports matching the checked-in booking deposit, or the listed amount for unlinked reviews, without a dispute, delay or denial. Two distinct approved resident reviews earn full review-coverage points. A verified resident photo uploaded in the last 30 days earns full recency points. The score appears only after two distinct active, approved residents have complete published reviews. Homes without published scores are labelled “Not rated yet” or “Awaiting verified resident feedback”. The portfolio computes its own five-part score from fictional feedback and dated gallery updates. No portfolio score certifies a stay.

Visit /trust for the calculation. Revoking residency, moderating a review, hiding a photo or disabling the author affects the next calculation. The server assigns photo provenance. The displayed date records upload time.

Budget priority ranks matching rooms by complete first-month cost, then monthly rent. Explicit room choices override automatic selection. Filters apply to each offer before ranking. Without managed beds the comparison can explain owner estimates. Location prefers the selected area and then the shortest known straight-line distance. Trust uses verified evidence in production. Equal matches are shown together.

Contact clicks count use of the approved email link. These clicks cannot establish delivery.

## Architecture and persistence
- app.py handles authentication, discovery, evidence, dashboards and moderation. web.py shares validated request, authorization and image helpers.
- housing.py implements the booking, contact, dispute, notification and inventory routes. inventory.py computes availability and pricing. See [DEPLOYMENT.md](DEPLOYMENT.md) for schema, transition and rollout details.
- model.py manages SQLite connections, initial records, public evidence aggregation and straight-line distances.
- summaries.py provides an optional server-side OpenAI summarizer of aggregate ratings. It omits names, free text, evidence files and contact details. Missing credentials, service errors and timeouts use the labelled recorded-data summary.
- On Vercel, public static files have a one-day browser cache. The deployed templates and nested CSS URLs use the first 12 characters of `VERCEL_GIT_COMMIT_SHA` to refresh assets when the commit changes. The build stamps CSS on the disposable checkout. Keep Flask’s private, no-store policy for dynamic pages, availability, uploads and evidence. Do not add a second conflicting cache rule in vercel.json.
- templates/ contains server-rendered Jinja pages and reusable components. static/ contains responsive CSS, browser location handling, images, icons and bundled typography. Attribution lives in static/images/CREDITS.md and static/fonts/OFL.txt.
- schema.sql defines users, pgs, verifications, reviews, food_ratings, safety_ratings, deposits, photos, reports and login_attempts. Listings reference owners. Residency and genuine reviews are unique per student and PG. Food, safety and deposit rows reference their parent review. Photo provenance distinguishes owner images from resident updates. Isolated `practice_stays`, `preview_feedback` and `practice_photos` hold fictional sample and shared-account practice data; this data is excluded from genuine review, analytics and Trust Score calculations. Featured placement is a listing field.
- SQLite and local keys live under instance/ by default. Uploaded files are re-encoded and stored in the database. Private evidence is served only to administrators. Keep backups out of source control.

## Environment
.env.example lists every supported setting. Configure variables in the process environment or through your hosting platform. The application does not automatically import a dotenv file.

| Variable | Purpose |
| --- | --- |
| NESTLY_DATA_DIR | Persistent private data directory. Defaults to instance/ under the project. |
| NESTLY_SECRET_KEY | Required stable signing secret for hosted or PostgreSQL deployments. SQLite can generate a private key file. |
| NESTLY_PORTFOLIO | Vercel defaults to 1. Local and standalone PostgreSQL default to 0. Only active without visible approved inventory or local fixtures. |
| NESTLY_DEMO | Local SQLite fixtures default to 1. Set 0 for an empty local catalogue. Ignored on Vercel and PostgreSQL. |
| NESTLY_PREVIEW_STUDENT_PASSWORD / NESTLY_PREVIEW_OWNER_PASSWORD | Legacy local fixture settings only. Production ignores these names. |
| NESTLY_ADMIN_EMAIL | Initial administrator address for a fresh non-demo database. |
| NESTLY_ADMIN_PASSWORD | Initial administrator password, at least 12 characters, supplied at first non-demo startup. |
| DATABASE_URL | PostgreSQL connection string for hosted operation. Local development uses SQLite when unset. |
| NESTLY_COOKIE_SECURE | Set to 1 when serving over HTTPS. Local HTTP defaults to 0. |
| OPENAI_API_KEY | Optional server-only key for AI feedback summaries. |
| OPENAI_MODEL | Chat Completions-compatible model, default gpt-4o-mini. |
| PORT | Local development port, default 5128. |

## Production setup
Run a WSGI server targeting app:app behind HTTPS, supply a stable signing key and persistent private storage, bootstrap a fresh non-demo database, and configure secure cookies. Set up reviewer operations for residency evidence and data retention. SQLite is intended for a single host with modest write volume. Hosted deployments use PostgreSQL for records and re-encoded uploads. HTTPS or localhost is necessary for browser geolocation. An email client is required for the mail contact link.

### Vercel
The existing Vercel project builds from the repository root. Configure DATABASE_URL, NESTLY_SECRET_KEY, NESTLY_ADMIN_EMAIL and NESTLY_ADMIN_PASSWORD securely. See [deployment and recovery](DEPLOYMENT.md).

## Tests
```powershell
python -m unittest -v test_nestly test_housing test_customer test_market test_production test_portfolio
python browser_check.py
python browser_workflow.py
python browser_housing.py
python browser_customer.py ../Nestly-QA/After 1440
python browser_customer.py ../Nestly-QA/Phone 390
python browser_market.py ../Nestly-Launch/After 1440
python browser_portfolio.py ../Nestly-Portfolio/After 1440
python browser_portfolio.py ../Nestly-Portfolio/Mobile 390
python browser_market.py ../Nestly-Portfolio/Switch 390 --switch
python build.py
```

Install Playwright with python -m pip install playwright and have Chrome available. browser_check.py checks responsive interactions at 320, 360, 390, 768, 1024, 1440 and 1920 pixels. browser_market.py starts with an empty catalogue under production policy and exercises ownership checks, room sorting, account recovery, booking and review moderation.

By default the browser scripts run local servers using disposable data. Only pass --live to browser_portfolio.py to exercise the public portfolio on the existing alias. It creates a private guest booking and cancels it. No customer credentials are needed.

See [the handoff](HANDOFF.md) for remaining operational work.

## Source and deployment status
The public repository is [md-suleiman/nestly](https://github.com/md-suleiman/nestly). The existing Production project serves https://nestlypg.vercel.app. See HANDOFF.md for release checks.
