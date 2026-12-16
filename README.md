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

First startup applies schema.sql and housing.sql, creates a local session signing key and seeds nine Bangalore Preview listings. Subsequent runs reuse the same database. These fictional properties, sample feedback and photos are not accommodation offers or genuine resident evidence. All nine listings have Illustrative feedback, but no genuine resident reviews, resident evidence or verified Trust Scores. Real users cannot submit to Preview listings; the shared practice student has a separate, isolated practice stay/review/photo workflow. Images, fonts and CSS are bundled for offline browsing. The server must remain running while you use the application.

## Try a private booking simulation

On Home or Explore, choose **Simulate booking** on an illustrative property. Select a bed and date, continue as the demo student, review the cost and accept the terms. Send the simulated request. Switch to the simulated owner to accept it, switch back to confirm, then record check-in and checkout as the owner. Open **Simulated bookings** to return to the scenario. Anyone with access to the same browser session can continue it. Logout or loss of the session ends access.

This flow is entirely separate from shared training accounts. It creates no real hold, contact, payment, review or analytics event. Public simulations cannot use genuine beds. The **Real bookings only** filter excludes illustrative homes.

## Demo logins
| Role | Email | Password |
| --- | --- | --- |
| Student | student@nestly.example | Local preview key |
| PG owner | owner@nestly.example | Local preview key |
| Admin | admin@nestly.example | Local preview key |

The password for these local demo accounts is generated on first startup and stored in the ignored `instance/preview.key` file. In PowerShell, read it with `Get-Content .\instance\preview.key`; if `NESTLY_DATA_DIR` is set, read `preview.key` from that directory instead. Do not copy this key into source control. Preview listings are clearly marked fictional. Their sample ratings, category feedback, deposit experiences and practice photos are stored separately from genuine reviews, residency evidence, owner analytics and Trust Scores. The shared practice accounts are `student` and `pgowner` locally. Hosted passwords must be non-empty values in the Production secret store. They are used when the practice accounts are first created; changing the environment variables does not reset existing password hashes. The student account has a completed and a current Preview stay. Only the current stay enables the practice review/photo form. The practice owner manages a private workspace listing and gallery. Owner contact for the public Preview catalogue is unavailable. Demo accounts use the reserved `.example` domain; the production catalogue owner is a disabled system account, not a login.

## Try the complete workflow

1. Register a PG owner. Add the address, terms, estimated prices and photos. Opt in to public email only if desired. In a separate browser profile, an administrator checks the listing, verifies the owner and mailbox independently, then activates the listing.
2. Open **Manage rooms & beds** in the owner dashboard. Add a numbered room, capacity, date, per-bed rent, deposit, one-time charges, policies and photos. Use individual bed controls for offline reservations, occupancy and maintenance.
3. Register a student. Filter Explore by move-in date or **Real bookings only**. Compare up to three homes. Open **Check availability** from a listing or comparison. Send a question or request a visit. The owner can respond in **Enquiries & visits**.
4. Select a bed and move-in date. Sign in or register if necessary. Check the selected bed, first-month total and policies, accept the terms and send a request. A pending hold lasts 24 hours. The owner can accept or reject it. Acceptance gives the student 48 hours to confirm. The student can cancel before check-in. The owner can cancel an accepted or confirmed reservation before check-in.
5. On arrival, the owner records check-in. Both users can inspect booking history, read notifications, download statements, and report disputes. Only the owner can record receipts and refunds. At departure, the owner checks the student out to release the bed.
6. Submit a redacted document for private administrator review. A booking never proves residency automatically. After approval, submit a stay review, ratings, deposit experience and resident photos. A second approved resident review is needed to publish a genuine Trust Score.

For a separate demonstration, sign in to the shared student and owner workspaces in different browser profiles. Choose **Try booking** on the student dashboard and respond from the private owner dashboard. Use fictional inputs only. Shared records are visible to other users of the same accounts. Catalogue cards are illustrative and cannot accept bookings. Moderation of real residency requires genuine accounts and independent evidence.

## Trust and verification
The five categories each contribute 20% of the final score. Food and safety average their four numeric subratings. Deposit transparency measures the percentage of verified deposit reports matching the checked-in booking deposit, or the listed amount for unlinked reviews, without a dispute, delay or denial. Two distinct approved resident reviews earn full review-coverage points. A verified resident photo uploaded in the last 30 days earns full recency points. The score appears only after two distinct active, approved residents have complete published reviews. Homes without published scores are labelled “Not rated yet” or “Awaiting verified resident feedback”; presentation homes show a separate simulated score.

Visit /trust for the user-facing explanation. Removing residency approval, moderating a review, hiding a photo or disabling its author affects the next calculation. Preview photographs are distinct from resident updates and owner galleries. Real upload provenance is assigned by the server. Verification is a human decision based on the submitted evidence. The upload date records submission time.

Comparison updates in place and preserves position and selections. Budget compares the lowest-rent available bed at each home using rent, deposit and disclosed charges. It prioritizes bookable offers, then uses estimates when none are bookable. Monthly rent breaks ties. Location prefers an exact locality, then the closest known coordinates. Trust compares presentation scores for an all-catalogue selection. If a genuine home is selected, only published verified scores qualify. Equal matches are shown together.

The shared student and owner accounts have separate private practice records. The student has one seeded stay-linked review and two saved homes. The owner has an editable private listing and example performance totals. Contact clicks count use of the email link. They do not confirm an email was sent.

## Architecture and persistence
- app.py handles authentication, discovery, evidence, dashboards and moderation. web.py shares validated request, authorization and image helpers.
- housing.py implements the booking, contact, dispute, notification and inventory routes. inventory.py computes availability and pricing. See [DEPLOYMENT.md](DEPLOYMENT.md) for schema, transition and rollout details.
- model.py manages SQLite connections, initial records, public evidence aggregation and straight-line distances.
- summaries.py provides an optional server-side OpenAI summarizer of aggregate ratings. It omits names, free text, evidence files and contact details. Missing credentials, service errors and timeouts use the labelled recorded-data summary.
- templates/ contains server-rendered Jinja pages and reusable components. static/ contains responsive CSS, browser location handling, images, icons and bundled typography. Attribution lives in static/images/CREDITS.md and static/fonts/OFL.txt.
- schema.sql defines users, pgs, verifications, reviews, food_ratings, safety_ratings, deposits, photos, reports and login_attempts. Listings reference owners. Residency and genuine reviews are unique per student and PG. Food, safety and deposit rows reference their parent review. Photo provenance distinguishes owner images from resident updates. Isolated `practice_stays`, `preview_feedback` and `practice_photos` hold fictional sample and shared-account practice data; this data is excluded from genuine review, analytics and Trust Score calculations. Featured placement is a listing field.
- The default instance/ directory stores nestly.sqlite3, media/, private evidence/ and session.key. Keep these together on durable storage with restricted filesystem access. Back up this directory consistently, for example while the server is stopped.

## Environment
.env.example lists every supported setting. Configure variables in the process environment or through your hosting platform. The application does not automatically import a dotenv file.

| Variable | Purpose |
| --- | --- |
| NESTLY_DATA_DIR | Persistent private data directory. Defaults to instance/ under the project. |
| NESTLY_SECRET_KEY | Optional persistent session signing secret. Local startup generates a key file when omitted. |
| NESTLY_DEMO | Defaults to 1 for local demo accounts. Hosted production migrations seed the nine read-only illustrative listings under a disabled reserved account; unapproved demo accounts cause migration to stop safely. |
| NESTLY_PREVIEW_STUDENT_PASSWORD / NESTLY_PREVIEW_OWNER_PASSWORD | Required on hosted first initialization of the shared practice accounts. Supply through the hosting secret store. |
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
The project includes `vercel.json` and a build step that copies static assets and applies PostgreSQL migrations during production builds. Configure `DATABASE_URL`, `NESTLY_SECRET_KEY`, `NESTLY_ADMIN_EMAIL`, and `NESTLY_ADMIN_PASSWORD` in the Vercel project's **Production** environment. The migration preserves genuine records, creates the disabled reserved catalogue owner, and idempotently adds the nine illustrative PGs; it refuses unrelated demo accounts, listings, or sample resident evidence rather than deleting data. Do not commit values or copy `.env` files into Git. Connect the public GitHub repository and configure automatic production deployments from `main` in Vercel. See HANDOFF.md for the current deployment status.

## Tests
```powershell
python -m unittest -v test_nestly test_housing test_customer
python browser_check.py
python browser_workflow.py
python browser_housing.py
python browser_customer.py ../Nestly-QA/After 1440
python browser_customer.py ../Nestly-QA/Phone 390
python build.py
```

Install Playwright with `python -m pip install playwright` and have Chrome available. The suites use temporary databases. The build applies migrations only in a production environment. browser_housing.py covers the three-role booking journey and accepts an existing directory argument to save screenshots. Run `python browser_check.py` with Playwright and Google Chrome installed to exercise responsive layouts and interactions at 320, 360, 390, 768, 1024, 1440 and 1920 pixels. See HANDOFF.md for verification results and continuation instructions.


The mobile workflow check runs its own temporary server and database. Install the test dependency with `python -m pip install playwright`, then run `python browser_workflow.py` with Chrome installed. It exercises genuine listing creation, residency approval, star-rating review moderation, reports and manual location fallback, plus the isolated student practice review/photo workflow and owner gallery management through rendered forms.

The customer browser tests enter through Home. They exercise the public simulation and a complete three-role stay using a disposable local database. They save synthetic desktop and mobile screenshots outside the checkout. No production database or account is needed for these commands.

## Source and deployment status
The public repository is [md-suleiman/nestly](https://github.com/md-suleiman/nestly). The existing Production project serves https://nestlypg.vercel.app. See HANDOFF.md for release checks.
