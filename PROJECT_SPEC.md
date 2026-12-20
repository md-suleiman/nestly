# Nestly project specification

**Product:** Nestly<br>
**Release:** Discovery and booking journey<br>
**Purpose:** Help students compare student accommodation using listing details and moderated, listing-specific resident evidence.

## Catalogue behaviour

- Home has one search field and shares optional filters with Explore. Reset preserves the typed query. Explore retains the search, sort and applied filters when returning from a property. Choose a date only for a particular room or bed. Ignore legacy search dates.
- Keep Home, Explore PGs and Compare centred independently of account actions. Highlight the active page with an icon and a soft green background. Reveal navigation on upward scroll, keyboard focus and account interaction. Respect reduced motion. Show a comparison count only after a selection. Guest account access offers login, signup and owner registration, with a separate My activity link only after a private action. Reserve identity and notification counts for signed-in roles.
- Rank each category from the full eligible inventory. Preview distinct homes across the rows where possible without changing total counts or Explore membership. Limit the recommendation preview to four homes and favour eligible requested sharing types. Keep up to 15 recent homes with their room, date and quote. Validate those offers again before use. Saved and compared offers have independent selections. Featured status never contributes to a score or recommendation.
- Respect the selected room, price, date and terms in each saved home and comparison. Recheck inventory and the signed quote on submission. Require a new review when the terms have changed.
- Apply review filters and ordering to every record before showing the first three. Keep disputes and delays visible. Self-catering homes have no meal ratings.
- Keep visit times explicit in India Standard Time. Support changes and cancellation until the appointment starts. Protect bookings, alerts and enquiries with the same private visitor key.

## Production rules

Vercel serves a separate 15-home portfolio while there are no approved active homes and NESTLY_PORTFOLIO is enabled. Show a dismissible first-visit disclosure on any catalogue entry page and explain the limits again before sending a booking or enquiry. Never enable local account aliases, seeding or role switching on hosted databases. Portfolio guest saves, requests, visits and notifications belong only to the browser session. Review coverage uses 155 fictional records across these homes. Search recognizes both Bangalore and Bengaluru on both sides of a query.

The first public listing turns off portfolio routes automatically. Genuine public listings require approval and an active owner. Genuine booking requires actual bed inventory. Owners provide a private management document. Administrators check ownership and contact before approval and can request changes. Listing profiles and single-use recovery codes are in housing.sql.

Filter rooms before pricing. Lowest initial cost uses rent, deposit and additional charges from the same eligible room. Budget comparison uses this criterion unless the student chooses a room. Recheck the date, price version, hold and permissions on submission.

## Visitor and selection rules

- Home and Explore share a listing card with a save control, comparison toggle, details and the available booking or enquiry action. Prices are per bed. A date, facilities and sharing must match the same offer. Date-filtered comparisons retain selected homes even when availability changes.
- The cost review step uses a signed session draft and a one-time selection nonce. The server checks the room version, date, occupancy, student role and consent before taking a hold.
- In local fixture mode only, each browser can use the simulated student and owner roles only for its own fictional scenarios. The catalogue has no real beds, owner enquiries or money transfers. A simulated response can advance to arrival for demonstration.
- Only complete, approved and independently verified reviews enter genuine aggregates. Display rating distributions from the same records. Only link a resident photograph to feedback by the same author at that home. Illustrations are confined to local fixture mode.

## Roles and workflows

### Student
- Register, log in, and update a display name.
- Search approved PG listings by city, locality, or name; filter by rent, facilities, sharing, gender category, availability, distance, and minimum Trust Score.
- Use a locality or browser geolocation as a distance origin.
- View listing details, owner-listed rent/deposit, facilities, food and safety information, Trust Score evidence, approved reviews and published photographs.
- Save listings and compare up to three homes.
- Submit residency evidence privately for admin review. Only a genuinely approved resident may submit a genuine review, food/safety ratings, deposit report, or resident photo update. In local development only, the shared practice student has a separate approved practice stay on a Preview PG and may submit only isolated, visibly labelled Sample feedback and practice photos.
- Report a listing or photograph.
- Filter by move-in and live bed availability. Ask for a visit, request a bed, confirm an accepted hold, cancel before check-in, track stays, review payment statements and report disputes.

### PG owner
- Register, log in, create listings, edit their own listings, and manage an owner-only gallery: add multiple photos, select a cover, and remove owner-uploaded photos without affecting resident photos.
- A new or edited listing returns to pending status until an administrator reviews it.
- View approved genuine feedback for listings they own. Practice listing activity is clearly identified and excluded from genuine owner analytics.

- Add rooms and beds with pricing, policies and images. Respond to enquiries, visits and requests. Check students in and out and record offline receipts and refunds.

### Admin
- Review and activate, reject, or deactivate listings.
- Approve or reject residency evidence; inspect the private evidence endpoint.
- Approve or reject reviews, manage accounts and featured visibility, and resolve or dismiss listing/photo reports.
- Verify owner contacts independently. Inspect genuine bookings, disputes, audit history and notifications. Resolve disputes without modifying payments.
- Featured status changes visibility only and does not affect a Trust Score.

## Trust and comparison rules
- Trust Score has five equally weighted categories: food quality, safety, deposit transparency, verified reviews, and recent verified-resident photos.
- Food and safety use the relevant four 1–5 resident rating fields. Deposit transparency is the percentage of approved resident reports matching the agreed checked-in deposit or the listing deposit for unlinked reports with no dispute, delay, or denial. Two distinct approved resident reviews earn full review-coverage points. A published resident photo from the last 30 days earns full recency points.
- A score is withheld until at least two distinct active residents have an approved residency record and a complete approved review for that PG. Moderation or account/listing changes affect the next calculation.
- Without approved reviews, a home displays “Not rated yet”. When approved evidence exists but has not reached the threshold, it displays “Awaiting verified resident feedback”. Catalogue listings display a separate simulated score from illustrative feedback and cannot accept resident submissions.
- Comparison displays current rents, deposits, locality, facilities, availability, Trust Scores and approved review counts.
- The nine built-in Bangalore Preview listings, sample feedback and photographs are fictional catalogue material, not accommodation offers or genuine resident evidence. Real students and owners cannot submit to or manage these local fixtures. The shared practice student uses a separate practice-only workflow on a Preview listing; sample ratings never enter genuine reviews, resident counts, owner analytics or Trust Scores. No paid promotion enters the score.

## Technology and data
- Python 3.11+, Flask 3, Jinja templates, vanilla JavaScript/CSS, Pillow image processing.
- SQLite is the local default. PostgreSQL is supported for hosted operation through `DATABASE_URL`; both schema files define user, PG, residency, review, rating, deposit, photo, report, favourite, upload, and login-attempt records, plus isolated `practice_stays`, `preview_feedback` and `practice_photos`.
- Listing ownership, resident-to-PG relationships, and review-to-rating/deposit relationships are enforced in the data model. Private evidence and uploaded image bytes are stored separately from public listing fields.
- Password hashes, signed sessions, CSRF validation, role/ownership guards, login throttling, upload validation/re-encoding, security response headers, and restricted admin evidence access are implemented server-side.
- Optional AI summarization sends aggregate approved rating/deposit data only. With no provider key or on provider failure, the UI shows the recorded-data summary instead.

## Accommodation release status

| Area | Status |
| --- | --- |
| Student, owner and admin local workflows | Implemented; integration and browser workflows pass |
| Preview sample catalogue and shared practice stays | Nine listings have listing-specific sample ratings/reviews; one completed and one current stay use isolated practice records |
| Owner photo gallery | Multiple uploads, cover selection and owner-only removal; resident photos are protected server-side |
| Search, filters, discovery and Bangalore localities | Implemented; browser checks cover search, geolocation, and filter paths |
| Listing details, owner edits, review moderation and resident proof | Implemented; tested with isolated SQLite data |
| Trust Score and comparison | Implemented from moderated records; score threshold, category calculation and featured-score independence are tested |
| Responsive UI and scrollbar | Browser checks cover 320, 360, 390, 768, 1024, 1440 and 1920 pixels, including measured login and registration centering; slim themed scrollbars retain native scrolling |
| SQLite persistence | Implemented; tests use temporary persistent SQLite files |
| Housing and reservations | Real and isolated demonstration bookings, visits, owner records, disputes and notification flows tested locally |
| PostgreSQL | Fresh and upgraded disposable schemas, repeated builds, Chrome and concurrent requests tested locally |
| Deployment | Existing Vercel deployment from main. See DEPLOYMENT.md for migration and rollout steps. |
| AI provider | Optional integration and fallback exist. No live provider test for this branch. |

## Deliberate limitations and pending work
- The nine fictional Bangalore homes and their photographs remain in local development only.
- Production uses Neon PostgreSQL. Resident verification requires human review. Email delivery, external geocoding and a live AI provider have not been configured. Owner email requires explicit visibility and a manual check. Internal requests need no email provider.
- Students and owners can update their display names and change their passwords. Shared practice accounts keep their assigned passwords. Single-use recovery codes support password reset. Email delivery and automated mailbox verification are unavailable.
- Budget, locality proximity and verified trust are independent priorities. Equal matches share the recommendation. Version 9 retires independent seeded history. A student’s illustrative history requires a feedback record linked to their own stay at the same PG; Preview sample and shared-account practice feedback is stored in `preview_feedback`, practice stays in `practice_stays`, and practice photos in `practice_photos`. Practice listing analytics use `pg_activity` with `practice=1`.
- Comparison selections are kept in the browser session. They are recalculated from current listing data when the comparison is rendered or refreshed.
- GitHub main is connected to automatic deployment by the existing Vercel project. Check each release for a Ready deployment and a healthy production alias.
- No gateway or checkout. Statements summarize off-platform owner records. Visits and enquiries allow a single response. Holds expire on demand. See DEPLOYMENT.md for state transitions and operational limits.
