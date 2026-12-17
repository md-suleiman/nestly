# Nestly accommodation release

This branch targets the existing Flask project `nestlypg` and the repository root. The production alias is [nestlypg.vercel.app](https://nestlypg.vercel.app). A feature branch is for review. Merging to `main` can start a production build and write to the configured database.

## Portfolio fallback

The only schema addition for this release is portfolio_spaces plus an updated-time index in housing.sql. All DDL is additive and repeatable on SQLite and PostgreSQL. No fixtures enter marketplace tables. Keep the database backup and restore rehearsal below as release gates. For a fresh build use the complete current schema. Never restore local QA data to production.

The existing Vercel project defaults to NESTLY_PORTFOLIO=1 when unset. Set it to 0 and redeploy for permanent marketplace-only operation. Portfolio routes stop automatically as soon as an approved home has an active owner. Do not enable NESTLY_DEMO on the host. Only curated licensed static images and the city hero go to the CDN. Check the public alias and commit metadata after rollout. With zero approved inventory, use python browser_portfolio.py ../Nestly-Portfolio/Live 1440 --live for an isolated guest check.

## Genuine marketplace migration

Take a consistent encrypted snapshot of all application tables including uploads, plus schema and sequence values. Restore into an isolated empty PostgreSQL instance. Compare row digests, column types, keys and sequences. Run two production builds against that copy and check original digests again. Use a different fresh database for browser workflows. Never send a developer database to production.

Two tables use CREATE TABLE IF NOT EXISTS. The listing_profiles table links one property to a management role, private evidence, house rules and reviewer feedback. The recovery_codes table stores a keyed digest and issue time per account. Production migration never seeds, deletes or reassigns existing accounts, PGs, reservations or evidence. Legacy approvals are retained. Subsequent submissions require proof and a manual contact check.

Production never registers the legacy role-switching endpoints or signs in fixture accounts. Historical fixture data stays in place. Protect the signing key separately. No new credentials or paid services are required.

## Storage and migrations

- Existing SQLite installations run `model.init` on startup. The previous catalogue migration runs first. The additional `housing.sql` transaction uses SQLite integer primary keys. PostgreSQL runs the same schema with identity columns inside the existing migration advisory lock in `postgres.migrate`.
- The new tables and indexes use `IF NOT EXISTS`. Existing PGs, users, evidence, photos, scores and reviews keep their identifiers. Only local development initializes fixture inventory. Legacy room counts remain estimates until an owner enters specific rooms. No existing room count creates a bookable bed by itself.
- `rooms`, `beds` and `room_photos` link unit prices, facilities and availability to a PG and its moderated photo gallery. Active bookings reserve a specific bed. The unique partial index `live_bed` includes pending, accepted and confirmed bookings. No separate inventory counter needs reconciliation.
- Each `bookings` record snapshots the offer, terms, PG name and bed label. A per-room version rejects stale submissions. Writers use SQLite `BEGIN IMMEDIATE` or the PostgreSQL transaction advisory lock before checking state and writing the changes, history and notifications. Deadlines use epoch seconds. Move-in dates and displayed times use India time.
- Open-ended stays block the bed until cancellation or check-out. Pending requests expire after 24 hours. Owner acceptance starts a new 48-hour student confirmation window. Availability ignores elapsed holds immediately. The next write or visit to a booking, inventory, notifications or dashboard page persists expiry and notices. No scheduler or email service is required.
- `payment_records` stores owner assertions for the first rent, deposit, charges and refunds. The application appends records and rejects excess amounts or duplicate receipt references per booking. No payment processor, card collection or gateway-confirmed status exists. A future processor should have separately authenticated events and idempotent provider identifiers.
- `enquiries` stores a question or visit request and an owner response. `contact_settings` requires owner opt-in and an independent administrator check to display an address. An address change clears the check. `notices`, `disputes`, `audit_log` and `session_epochs` support private updates, decisions and session revocation.
- `review_stays` associates a verified review with a checked-in booking for that same student and PG. Only its agreed deposit enters the existing deposit comparison. The rest of the five-part Trust Score remains unchanged. Booking acceptance, confirmation and check-in do not grant review rights.

## Release checklist

1. Run the commands in README.md and inspect the branch diff. Use a disposable database for browser tests. Keep personal records and credentials out of screenshots, logs and Git.
2. Confirm a recoverable backup or point-in-time restore point for the intended PostgreSQL database. Test repeated migration on an isolated database before releasing. The project uses the existing environment names in `.env.example` with no new required variables.
3. For a functional hosted Preview, set independent Preview values for `DATABASE_URL` and `NESTLY_SECRET_KEY` in the existing Vercel project. For a fresh isolated database supply NESTLY_ADMIN_EMAIL and NESTLY_ADMIN_PASSWORD. Initialize that database with `python postgres.py` from a trusted environment scoped only to Preview. The Preview build deliberately skips production migrations. Do not give Preview access to production data or secrets.
4. After review, merge the feature branch into `main` when authorized. Preserve the existing Production settings. Vercel runs `python build.py` from the repository root, copies static assets and calls the PostgreSQL migration only under `VERCEL_ENV=production`. Hosted startup requires persistent PostgreSQL. Never add a SQLite fallback.
5. Check the deployment source SHA, build logs, Ready state and alias. Open the actual domain. Check discovery, comparison, login and role restrictions. Confirm retired routes fail closed. Run complete transaction tests on a disposable database. Verify persistence across requests. Avoid creating fictional public offers or submitting personal documents as tests.
6. If a release fails, restrict traffic and roll forward with a fix. Keep prior releases with public fixtures isolated. Retain all data and additive tables. An older application cannot manage new stays, so pause booking operations and reconcile outstanding holds before reopening. Do not reset the database or drop booking history.

## Operational limits

The current writer lock serializes transactions across the application. Measure contention before increasing write volume. The enquiry inbox supports one reply per request. Visit acceptance is an agreement between the parties, without calendar synchronization. Contact verification and residency checks are human decisions. Define evidence retention, privacy review and financial reconciliation procedures before a broad rollout. Internal alerts are displayed on subsequent requests.
