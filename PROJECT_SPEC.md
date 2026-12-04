# Nestly project specification

**Product:** Nestly<br>
**Tagline:** Real Reviews, Real Residents, Real Homes.<br>
**Purpose:** Help students compare student accommodation using listing details and moderated, listing-specific resident evidence.

## Roles and workflows

### Student
- Register, log in, and update a display name.
- Search approved PG listings by city, locality, or name; filter by rent, facilities, sharing, gender category, availability, distance, and minimum Trust Score.
- Use a locality or browser geolocation as a distance origin.
- View listing details, owner-listed rent/deposit, facilities, food and safety information, Trust Score evidence, approved reviews and published photographs.
- Save listings and compare up to three homes.
- Submit residency evidence privately for admin review. Only an approved resident may submit a review, food/safety ratings, deposit report, or resident photo update.
- Report a listing or photograph.

### PG owner
- Register, log in, create listings, edit their own listings, upload listing photographs, and maintain availability, rent, deposit, facilities, and accommodation preferences.
- A new or edited listing returns to pending status until an administrator reviews it.
- View approved feedback for listings they own.

### Admin
- Review and activate, reject, or deactivate listings.
- Approve or reject residency evidence; inspect the private evidence endpoint.
- Approve or reject reviews, manage accounts and featured visibility, and resolve or dismiss listing/photo reports.
- Featured status changes visibility only and does not affect a Trust Score.

## Trust and comparison rules
- Trust Score has five equally weighted categories: food quality, safety, deposit transparency, verified reviews, and recent verified-resident photos.
- Food and safety use the relevant four 1–5 resident rating fields. Deposit transparency is the percentage of approved resident reports matching the current listed deposit with no dispute, delay, or denial. Two distinct approved resident reviews earn full review-coverage points. A published resident photo from the last 30 days earns full recency points.
- A score is withheld until at least two distinct active residents have an approved residency record and a complete approved review for that PG. Moderation or account/listing changes affect the next calculation.
- Without approved reviews, a home displays “Not rated yet”. When approved evidence exists but has not reached the threshold, it displays “Awaiting verified resident feedback”. Preview listings display “Preview · no resident score” and cannot accept resident submissions.
- Comparison displays current rents, deposits, locality, facilities, availability, Trust Scores and approved review counts.
- The five built-in Bangalore Preview listings and their photographs are fictional catalogue material, not accommodation offers. They are read-only, accept no owner contact or resident evidence, and never enter Trust Score or Value for Money rankings. No paid promotion enters the score.

## Technology and data
- Python 3.11+, Flask 3, Jinja templates, vanilla JavaScript/CSS, Pillow image processing.
- SQLite is the local default. PostgreSQL is supported for hosted operation through `DATABASE_URL`; both schema files define user, PG, residency, review, rating, deposit, photo, report, favourite, upload, and login-attempt records.
- Listing ownership, resident-to-PG relationships, and review-to-rating/deposit relationships are enforced in the data model. Private evidence and uploaded image bytes are stored separately from public listing fields.
- Password hashes, signed sessions, CSRF validation, role/ownership guards, login throttling, upload validation/re-encoding, security response headers, and restricted admin evidence access are implemented server-side.
- Optional AI summarization sends aggregate approved rating/deposit data only. With no provider key or on provider failure, the UI shows the recorded-data summary instead.

## Implementation status (verified locally on 2026-12-04)

| Area | Status |
| --- | --- |
| Student, owner and admin local workflows | Implemented; integration and browser workflows pass |
| Search, filters, discovery and Bangalore localities | Implemented; browser checks cover search, geolocation, and filter paths |
| Listing details, owner edits, review moderation and resident proof | Implemented; tested with isolated SQLite data |
| Trust Score and comparison | Implemented from moderated records; score threshold, category calculation and featured-score independence are tested |
| Responsive UI and scrollbar | Browser checks cover 320, 360, 390, 768, 1024, 1440 and 1920 pixels, including measured login and registration centering; slim themed scrollbars retain native scrolling |
| SQLite persistence | Implemented; tests use temporary persistent SQLite files |
| PostgreSQL production operation | Neon PostgreSQL connected and production persistence verified |
| AI provider | Optional integration and fallback exist; no live credentialed provider test |
| GitHub/Vercel production deployment | UX release `7f19df1` is on public main; Vercel reports Ready and the production alias is live |

## Deliberate limitations and pending work
- The five built-in Bangalore Preview listings and their photographs are fictional demonstrations, not real verified homes.
- The production catalogue currently has no genuine approved listings; public empty states are intentional.
- Production uses Neon PostgreSQL. Resident verification requires human review. Email delivery, external geocoding and a live AI provider have not been configured. Owner contact uses a `mailto:` link.
- Profile editing currently changes only the display name. Password reset and email verification are not implemented.
- Comparison selections are kept in the browser session. They are recalculated from current listing data when the comparison is rendered or refreshed.
- GitHub main is connected to automatic deployment by the existing Vercel project. Check each release for a Ready deployment and a healthy production alias.
- No rent payments, booking checkout, or complex chat are in scope.

## Current UX release — 2026-12-04
Commit `7f19df1` is deployed to the existing Vercel project and `https://nestlypg.vercel.app` is Ready. Public routes and the deployed login, listing Preview state, and comparison presentation were checked in Chromium. The production catalogue still contains only five read-only fictional Preview listings; there are no genuine approved owner listings or resident evidence.

## Historical release status — 2026-12-04
The public source is available on [GitHub](https://github.com/md-suleiman/nestly). The Vercel project is linked to main and its production domain is assigned. The application passed the production migration and cross-role workflow against an isolated PostgreSQL server. Production is live on https://nestlypg.vercel.app with the primary workflows verified. The public catalogue awaits genuine owner submissions. See HANDOFF.md for release instructions.

The final scrollbar/filter polish was pushed as `929f008` and its Vercel Production deployment reported Ready. Live Chromium verification confirmed the homepage, Explore filter apply/clear behavior, Trust Score guide, working vertical scrolling, and no horizontal overflow; production currently returns an honest empty-listing state.
