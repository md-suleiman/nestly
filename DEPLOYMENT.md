# Nestly accommodation release

This branch targets the existing Flask project `nestlypg` and the repository root. The production alias is [nestlypg.vercel.app](https://nestlypg.vercel.app). A feature branch is for review. Merging to `main` can start a production build and write to the configured database.

## Customer journey migration

Before merging, take an encrypted, consistent backup of the existing PostgreSQL application tables and sequence values. Restore it into an empty, isolated PostgreSQL instance. Run the production build twice there and compare pre-existing rows and identifiers before releasing. Keep all archives, recovery scripts and private media outside Git and Vercel uploads.

This release adds only the `simulations` table and three indexes to the previous accommodation schema. Each row belongs to a random browser capability stored as a digest. One active scenario per browser and catalogue PG is permitted. Real booking, payment and availability tables are independent. No new environment variables, background services or payment credentials are required. The previous application can run against the additive schema. For rollback, restore the previous deployment and leave the extra table intact. Never replace a live database with a snapshot.

## Storage and migrations

- Existing SQLite installations run `model.init` on startup. The previous catalogue migration runs first. The additional `housing.sql` transaction uses SQLite integer primary keys. PostgreSQL runs the same schema with identity columns inside the existing migration advisory lock in `postgres.migrate`.
- The new tables and indexes use `IF NOT EXISTS`. Existing PGs, users, evidence, photos, scores and reviews keep their identifiers. The only seeded inventory belongs to the shared owner's private workspace. Legacy room counts remain estimates until an owner enters specific rooms. No existing room count creates a bookable bed by itself.
- `rooms`, `beds` and `room_photos` link unit prices, facilities and availability to a PG and its moderated photo gallery. Active bookings reserve a specific bed. The unique partial index `live_bed` includes pending, accepted and confirmed bookings. No separate inventory counter needs reconciliation.
- Each `bookings` record snapshots the offer, terms, PG name and bed label. A per-room version rejects stale submissions. Writers use SQLite `BEGIN IMMEDIATE` or the PostgreSQL transaction advisory lock before checking state and writing the changes, history and notifications. Deadlines use epoch seconds. Move-in dates and displayed times use India time.
- Open-ended stays block the bed until cancellation or check-out. Pending requests expire after 24 hours. Owner acceptance starts a new 48-hour student confirmation window. Availability ignores elapsed holds immediately. The next write or visit to a booking, inventory, notifications or dashboard page persists expiry and notices. No scheduler or email service is required.
- `payment_records` stores owner assertions for the first rent, deposit, charges and refunds. The application appends records and rejects excess amounts or duplicate receipt references per booking. No payment processor, card collection or gateway-confirmed status exists. A future processor should have separately authenticated events and idempotent provider identifiers.
- `enquiries` stores a question or visit request and an owner response. `contact_settings` requires owner opt-in and an independent administrator check to display an address. An address change clears the check. `notices`, `disputes`, `audit_log` and `session_epochs` support private updates, decisions and session revocation.
- `review_stays` associates a verified review with a checked-in booking for that same student and PG. Only its agreed deposit enters the existing deposit comparison. The rest of the five-part Trust Score remains unchanged. Booking acceptance, confirmation and check-in do not grant review rights.

## Release checklist

1. Run the commands in README.md and inspect the branch diff. Use a disposable database for browser tests. Keep personal records and credentials out of screenshots, logs and Git.
2. Confirm a recoverable backup or point-in-time restore point for the intended PostgreSQL database. Test repeated migration on an isolated database before releasing. The project uses the existing environment names in `.env.example` with no new required variables.
3. For a functional hosted Preview, set independent Preview values for `DATABASE_URL` and `NESTLY_SECRET_KEY` in the existing Vercel project. For a fresh isolated database also supply `NESTLY_ADMIN_EMAIL`, `NESTLY_ADMIN_PASSWORD`, `NESTLY_PREVIEW_STUDENT_PASSWORD` and `NESTLY_PREVIEW_OWNER_PASSWORD`. Initialize that database with `python postgres.py` from a trusted environment scoped only to Preview. The Preview build deliberately skips production migrations. Do not give Preview access to production data or secrets.
4. After review, merge the feature branch into `main` when authorized. Preserve the existing Production settings. Vercel runs `python build.py` from the repository root, copies static assets and calls the PostgreSQL migration only under `VERCEL_ENV=production`. Hosted startup requires persistent PostgreSQL. Never add a SQLite fallback.
5. Check the deployment source SHA, build logs, Ready state and alias. Open the actual domain. Exercise discovery, comparison, both shared accounts, the private booking cycle and role restrictions. Verify persistence across requests. Avoid creating fictional public offers or submitting personal documents as tests.
6. If a release fails, re-promote the prior working deployment while investigating. Retain all data and additive tables. An older application cannot manage new stays, so pause booking operations and reconcile outstanding holds before reopening. Do not reset the database or drop booking history.

## Operational limits

The current writer lock serializes transactions across the application. Measure contention before increasing write volume. The enquiry inbox supports one reply per request. Visit acceptance is an agreement between the parties, without calendar synchronization. Contact verification and residency checks are human decisions. Define evidence retention, privacy review and financial reconciliation procedures before a broad rollout. Internal alerts are displayed on subsequent requests.
