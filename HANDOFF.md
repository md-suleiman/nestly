# Nestly handoff

## Discovery refinements · after PR #9

- [x] Restore rounded icon navigation with independent centring and scroll reveal. Keep the account menu, booking shortcuts and private activity. Check the shared filter panel in both Home and Explore, including focus, Reset, Back and mobile scrolling.
- [x] Version public assets by deployment, including the CSS font, hero and select indicator. One day of public caching applies only to static files. Keep private responses uncached.
- [x] Run 72 automated checks and verify a restore plus two build rehearsals on disposable PostgreSQL. No schema, catalogue or payment changes.
- Before release, run the browser commands below and in README. Check the deployed Git SHA on the Vercel alias, repeat the private catalogue booking flow and compare fresh and returning browser loads. Keep screenshots and backups outside Git.
- To roll back, promote the previous production deployment at 646e7b854216723c7a95682200de2c4a06a7fda4. Preserve live records.

## Marketplace interface · after PR #8

- [x] Start from 19a10d5. The existing deployment of that commit is the rollback point. No changes to schema, payment processing, Trust Score weights or inventory.
- [x] Keep primary links centred even when the comparison count or private activity changes. Check guest and member menus separately. Use the keyboard as well as touch for search suggestions and filters.
- [x] Check card actions, cost grouping, mobile reviews, role-specific summaries and booking forms. Currency presentation uses whole rupees with Indian digit grouping.
- [x] Restore the encrypted pre-release snapshot to isolated PostgreSQL. Check original table digests through two build rehearsals.
- Re-run the suites in README before merging. Confirm GitHub main and production alias metadata match, then test only private catalogue bookings on the public site. Use disposable databases for authenticated and owner workflows. Do not expose production credentials to preview builds.
- Screenshots, timing traces and encrypted backups stay outside Git. See the release PR for verification status.

## Simpler search and guest navigation · after PR #7

- [x] Confirm main, the public site and PR #7 match fa66633. Keep that deployment as the rollback point. No schema, environment, Trust Score or payment changes.
- [x] Use one search field and one Explore filter panel. Pick dates in room selection. Ignore stale discovery dates and preserve explicit choices through checkout and authentication.
- [x] Separate private guest activity from login. Keep Compare conditional and account actions inside the signed-in menu. Show varied Home previews with independent totals.
- [x] Restore the encrypted snapshot locally and rehearse two builds with matching original table digests. Keep local evidence and backup files outside Git.
- [x] Check the dashboard menu closes after following a same-page link and that My activity fits alongside three selections at 320px.
- For release evidence see the associated pull request. For future changes run the suites in README, check the production alias against main and limit public booking checks to isolated fictional inventory.

## Home and room continuity · after PR #6

- [x] Start from fb8ad17, confirmed on GitHub main and the Vercel production alias. Preserve this deployment as the rollback point.
- [x] Restore independent Home rows, a short recommendation preview, compact account controls, a first-visit notice and a desktop booking shortcut. Preserve the existing phone action.
- [x] Expose Budget limits in links and forms. Keep room and date history separate from Save and Compare. Return to the source card after detail section jumps with native links and progressive scroll restoration.
- [x] Edit only the 155 fictional review bodies. Compare all remaining review fields to fb8ad17. No change to Trust Scores, genuine reviews, production inventory, schema or settings.
- [x] Run 66 isolated unit tests and the build. Rehearse the encrypted backup on local PostgreSQL. Both rehearsal builds preserved every original table digest. Browser checks include all three roles, guest journeys and the real-inventory transition on disposable data.
- [x] Regression runs exposed a browser-restored price overriding the URL after Back, a tablet gap between booking actions and a test comparing different preferences. Correct those paths and rerun with and without JavaScript.
- [x] PR #7 reached the production alias at fa66633. Release checklist for that branch. Compare the merge SHA to GitHub main and the Vercel production alias, run both guest browser journeys only while the fictional catalogue is active and compare original data against the pre-release snapshot. Record the outcomes in the PR. Keep QA images, credentials and recovery files outside Git.

## Discovery and booking release · December 18

- [x] Start from daa4317 on feature/portfolio-discovery. No unrelated edits in the checkout. Replace the persistent strip with a first-visit disclosure and clarify the effects of submitting requests.
- [x] Rank collections independently. Carry the room and move-in date through Save, Compare, account creation and checkout. Use the visitor’s actual history for dashboard counts.
- [x] Review all catalogue images, update six photo sources and curate the 155 fictional records. Expand reviews after sorting and filtering. Exclude meal ratings for self-catering homes.
- [x] Support multi-topic, room-specific replies, visit times, changes and cancellation. No new schema, real transactions or external messages.
- [x] Restore the encrypted pre-release archive in an isolated PostgreSQL cluster. Check every original table and sequence and rehearse two production builds. Do not commit the private archive or restore into a running installation.
- [x] All 61 unit tests passed. Disposable browser checks covered all three roles, switching to genuine inventory, the 15 homes and 45 images in Chrome, booking, cancellation, bed release, visits and a selected single room through sign-in. A first visual pass found an uneven visitor grid and clipped date on narrow screens. Both were corrected and rechecked. The initial PostgreSQL harness reused a database with different disposable admin credentials. Sharing one temporary bootstrap credential across those test runs fixed the harness.
- [x] PR #6 merged as 32fc258. The production alias matched and the desktop booking journey passed. An immediate mobile return from the details page occasionally lost search filters before the deferred script ran. The follow-up on the same branch renders the filtered return link on the server with the property anchor. The local browser regression deliberately omits that script on the detail page.
- [ ] Verify the follow-up SHA on the production alias and repeat the two guest journeys. See README for the commands. Check that no genuine inventory is active before conducting live booking tests.

## Hosted verification · PR 4 · December 17

GitHub merged the application as 84b5349. Vercel production served that SHA on nestlypg.vercel.app. PostgreSQL held zero active approved homes and the catalogue rendered 15 properties with 45 distinct images. Existing records matched the pre-release backup when checked after rollout, excluding transient login throttling data. Real payments remain disabled.

All 54 unit tests passed. Desktop and mobile guest walks covered discovery, saves, comparison, automatic responses, confirmation, notifications, visits and cancellation. The administrator signed in and opened moderation queues on production. Use the local disposable marketplace tests for owner approval and genuine stay operations. Never promote a QA listing on the public site.

The live browser test could select the sort order before the filtered page had finished loading. The follow-up waits for the loaded document and checks that the rent cap, Wi-Fi filter and selected order persist. Use the README browser_portfolio.py commands, adding --live only when checking the running portfolio. Check the current deployment SHA after merging changes.

## Portfolio catalogue · December 17

- [x] Recovered the nine original homes and feedback, added six distinct homes, updated image credits and kept genuine data separate. The public fallback uses inventory.offer and model.aggregate. Search matches both city spellings.
- [x] Added guest room selection, private bookings and auto-acceptance, confirmation, history, cancellation, visit replies, saves and notifications. The only migration adds portfolio_spaces and an index. Restored the encrypted pre-release database and rehearsed two builds without changing previous records.
- [x] Tested all 45 previous cases, new portfolio regressions, seven layouts and mobile onboarding through the automatic switch to a genuine catalogue. Fixed missing reserved-bed labels, past visit times, receipt deadlines and a browser test that targeted a hidden dropdown option.
- [ ] At commercial launch set NESTLY_PORTFOLIO=0 and redeploy. Until then use the README switch test before any inventory change. Preserve the separation of real accounts and guest state, the score evidence boundary and private proof uploads. Do not activate the old shared development accounts on Vercel. No real payments or external delivery.
- For subsequent work inspect Git status, the merged PR, deployment metadata and the public alias first. Re-run the README tests after changes. Do not replace the production database.

## Genuine marketplace · December 17

- [x] Production excludes fixture accounts, properties, routes and uploads without removing records. Simulations remain local only.
- [x] Added per-room cost sorting and filters, room choices, guest cost review before authentication, owner proof and feedback, house rules, account recovery, booking progress, review rendering and mobile actions.
- [x] Verified encrypted logical restore and two repeat builds on an isolated PostgreSQL cluster. Exercised production policy on fresh local SQLite and PostgreSQL. See README for the current suite. Fixed a browser test that selected both upload inputs after ownership proof was added, corrected a missing test payload, and restored explicit independent verification wording after a regression check.
- [x] All 45 regression and workflow tests passed. The Chrome suites covered the seven requested viewport widths, mobile and desktop registration and booking, dispute resolution, payment statements, moderation and recovery. Hosted inventory must be checked separately after rollout.
- [ ] Before taking customers, inspect pending listings, verify ownership and availability, publish only approved inventory and define privacy, retention, recovery and dispute procedures. No payment gateway or email delivery is enabled.

Continue from the latest origin/main and check git -c safe.directory=C:/Users/suneh/Documents/Codex/2026-12-03/master-development-prompt-nestly-act-as/outputs/Nestly status before editing. Use a separate disposable directory for SQLite tests. Read DEPLOYMENT.md and verify the Vercel alias SHA against the merge before reporting a release. Never re-enable hosted fixtures. Check admin queues manually before activating real properties. All entries below are historical.

## Customer journey overhaul

- Started from 72557a9 after a live navigation audit. Added a signed-session simulation, price review and authentication return path. A test restore of the encrypted backup and two PostgreSQL builds preserved the original 30 tables. The new simulations table is independent of the payments, reviews and inventory tables.
- Connected discovery, comparison, saved state, room selection, galleries and review distribution to the existing data. The dashboards separate active requests from history and prioritize deadlines. Transaction records remain owner-reported and no payment service is enabled.
- Verified locally with 36 tests, browser_check.py, browser_workflow.py, browser_housing.py, browser_customer.py at 1440 and 390 and python build.py. The responsive checks also cover 320, 360, 768, 1024 and 1920. The homepage-first script creates a temporary database, synthetic accounts, a long review and isolated booking scenarios. Keep screenshots outside this repository.
- During QA a new Disputes shortcut made the old browser selector ambiguous. The test now selects a dispute record. Other findings included stale saved cards, room selection ignoring the comparison date, missing gallery loading and a clipped mobile filter label. The automatic checks use real controls and wait for the new comparison DOM and loaded images. The price-filter test checks the matching card because autocomplete still lists the search term.
- Restored a fresh encrypted pre-release snapshot of 30 application tables and 17 sequences into local PostgreSQL. All original row digests survived two production builds. The nine catalogue pages, their room inventories, a three-home comparison and the complete simulation also passed on this restore.
- To continue, fetch main and check GitHub and Vercel for the deployed merge SHA before editing. Use the test commands in README.md. See DEPLOYMENT.md for the additive schema and rollback procedure. Check /explore from Home, compare two homes, then simulate booking through check-out. Never send real requests or change genuine records for production QA. No new production environment variables are required.


## December 15 · Accommodation release

Start from the current main branch. [PR #1](https://github.com/md-suleiman/nestly/pull/1) merged as 3ba432e. Vercel built that commit for Production and assigned nestlypg.vercel.app. Older sections below describe previous releases.

- Before release, an encrypted PostgreSQL backup was restored locally. Both migration rehearsals preserved all original table digests. The hosting environment and payment settings were left unchanged.
- Live Chrome checks exercised all three dashboards, comparison, login and logout, a private visit enquiry, notices and a demonstration booking through check-out. Both demonstration beds reopened. No real listing, payment or evidence was created.
- Production Chrome logged a blocked inline SVG on select controls. The follow-up uses a same-origin static icon and adds console error checks to both the responsive and accommodation suites. Verify the deployed icon in Explore, Compare and room management on each release.
- For future changes, inspect Git status and the current deployment SHA, run the README checks and follow DEPLOYMENT.md. Preview requires a separately configured database and signing secret. Reservation expiry runs on requests. Payment entries are owner records only. Residency and contact checks remain independent human decisions.

### Pre-release checks

- Final local QA passed 29 tests plus browser_check.py, browser_workflow.py and browser_housing.py across 320, 360, 390, 768, 1024, 1440 and 1920 px. The photo check now waits for the decoded image. Desktop room layout and price alignment were corrected after screenshot review.
- PostgreSQL in disposable local schemas passed fresh initialization, fba5300 upgrade, repeat production-mode builds, three-role Chrome flow and record preservation after rebuild. Three concurrent PostgreSQL requests for one bed returned 302, 409 and 409. These rehearsals used disposable databases.
- Linked approved resident reports to checked-in booking prices, required independent contact checks and consent, added session revocation, security headers and rate limits. Fixed an isolated catalogue test by keeping the verified evidence query out of fictional listings entirely.
- Integrated room management, booking state changes, visit replies, receipts, disputes, dashboard records and notifications. Local Chrome, PostgreSQL and SQLite flows reached check-out.
- Added housing.sql for both databases, isolated workspace inventory and shared web helpers. Existing 19 SQLite tests passed.

## December 5 • Presentation scores and linked feedback

Migration 9 adds property-specific feedback to the existing nine-home catalogue. The initial counts range from three to eleven. Later student submissions can change those counts. The migration removes the shared student's obsolete independent history while preserving authored feedback linked to stays. Verified evidence and scores remain in their original fields and tables.

Presentation scoring uses five equal categories, with feedback coverage and dated stay photographs serving as the illustrative counterparts to verified review coverage and resident photo updates. Discovery uses the relevant display score. Mixed comparisons rank only verified scores, and comparisons consisting entirely of catalogue homes rank their presentation scores. Equal leaders remain tied.

PostgreSQL fresh setup, upgrade from the actual f8541a5 build, and repeated migration were exercised in isolated schemas. For the next release run the unit suite, browser_check.py, browser_workflow.py and build.py. Check the deployment SHA and verify Explore score sorting, Trust priority and the student's Review history on the public alias.


## December 5 • Catalogue galleries and residency requests

Migration 8 installs curated stock galleries on the nine catalogue homes and adds separate illustrative feedback to the original private owner listing. Each listing has one cover and two additional gallery images; uploaded contributions remain separate. Shared owner access to a workspace detail page is owner-scoped. Genuine verification requests record the submission date on each submission, including resubmission. Older requests without a recorded date retain that distinction. Evidence downloads require administrator access.

Run the unit, browser workflow, responsive and build commands in README before release. Check all nine albums on the production alias and verify the deployment commit. Never import illustrative feedback into resident reviews.


## Latest release — Preview reviews and practice residency

- Added nine listing-specific Preview feedback sets (27 seeded sample reviews) and isolated practice feedback/photo records. The seeded student has one completed and one current stay; the current stay begins without a review. All sample feedback is labelled and excluded from genuine review tables, resident counts, owner analytics and Trust Scores.
- Added SQLite and PostgreSQL schema support for practice stays, Preview feedback/photos, review residency status, photo captions and cover selection. An isolated migration from the original SQLite schema preserved a pre-existing genuine listing/photo and seeded the separate Preview data. Production public routes successfully read the new Preview feedback after deployment; no direct database inspection was performed.
- Added a server-authorized practice review/photo workflow and owner gallery add/set-cover/remove actions. Expanded unit and browser tests cover practice submission, genuine verification/moderation, gallery ownership, sample-to-listing associations and photo mapping.
- Local verification passed: `python -m unittest -v test_nestly` (17 tests), `python browser_check.py` (seven responsive widths), `python browser_workflow.py` (genuine and practice flows), and `python build.py`. The build ran locally without `VERCEL_ENV=production`, so this does not verify the production PostgreSQL migration.
- Feature commit `bf04186f0d5ec40a4a27ab3ee3041afd68cb8cb8` was pushed to `main` and deployed Ready as `dpl_CX8ifTUn43j4KCDidP5F6Adm4Tdy`. Vercel deployment metadata matched that SHA. The public alias returned HTTP 200; production Explore showed all nine Preview PGs, and Aster House showed its 4.3/5 rating and three listing-specific Sample reviews.
- Production student/owner login checks could not proceed: `vercel env run -e production` returned empty values for both `NESTLY_PREVIEW_STUDENT_PASSWORD` and `NESTLY_PREVIEW_OWNER_PASSWORD`, so the browser's required-field validation stopped before submitting credentials. No production login attempt or review/photo/gallery mutation was made. Existing practice-account password hashes are not reset when those environment values change; the configured values must match the existing credentials.
- Image assets are locally bundled and credited in `static/images/CREDITS.md`. No database, private evidence, credentials, or uploads are included in the working changes.

## Current release, December 4

- Implemented in-place comparison updates and session-persisted Budget, Location and Trust preferences. The browser suite measures scroll position across selection changes.
- Added separate Home navigation, inline account validation, password visibility and a five-character minimum for ordinary accounts.
- Migration 4 adds four public Preview homes, two role-restricted practice accounts, a private owner listing, separate practice review history and listing activity counters. Public resident evidence excludes all illustrative accounts.
- Production bootstrap additionally requires NESTLY_PREVIEW_STUDENT_PASSWORD and NESTLY_PREVIEW_OWNER_PASSWORD. Both names are configured on the existing Vercel project. Preserve the existing database and credentials.
- Passed 15 local integration tests, browser_check.py at all seven widths including exact scroll retention, browser_workflow.py and build.py.
- Continue from main. Run the unittest suite, both browser scripts and build.py before publishing. Verify the production deployment using the alias, both practice accounts, nine public previews, owner privacy, comparison changes and an actual admin login. No AI provider key is configured.

### Production verification

Application commit `4937a8e` built from GitHub main, ran the PostgreSQL migration and reached Ready on the existing production domain. Chrome checked the live routes and filters at all seven widths. Both practice logins, three student history entries, two saved homes, private owner edit access, nine public Preview homes, each comparison priority and scroll retention passed. A live registration and fresh login preserved a profile update. A separate owner submitted a private photograph and listing, the admin inspected and rejected it, and the test accounts were deactivated. The first live comparison run timed out after navigation. A fresh run that waited for JavaScript initialization passed. No application error appeared in the completed checks.

For the next release, fetch origin/main, inspect the working tree, run the four commands above, scan the staged contents and main history, then push normally. Match the deployment Git SHA to main with Vercel inspect and verify the public alias before recording success. Preserve the approved catalogue, genuine records, private uploads and production secrets.

## Earlier releases


> **Historical checkpoints follow.** Dated status, release and deployment notes below record prior states and must not be used as current instructions. The current production status is maintained in the section immediately below.

## Current release status — deployed and verified (2026-12-04)
- UX release commit `7f19df12f48cfd8ab9a179014fd865868baa2656` is pushed to GitHub `main`.
- The existing Vercel project automatically deployed the UX release and reached **Ready**. A documentation-only follow-up was also deployed successfully; `https://nestlypg.vercel.app` is assigned to the current Ready production deployment.
- Live public routes `/`, `/explore`, `/trust`, `/compare`, and `/login` returned HTTP 200. Production Chromium checks confirmed centered login layout at 320, 360, 390, 768, 1024, 1440 and 1920 pixels, no horizontal overflow, working images, and no page or console errors on the inspected routes.
- The production homepage and a read-only comparison of two Preview homes showed consistent Preview labels, unavailable Trust Scores, no empty category bars, and no false Value for Money recommendation.
- Local verification passed: 12 unit/integration tests, `browser_check.py`, `browser_workflow.py`, and `build.py`. Authenticated owner/admin/student workflows were tested locally; no production user or resident data was created for this UI release.
- The existing production database, environment variable values and Vercel configuration were not changed.
- Production has five fictional, read-only Preview listings and no genuine approved owner listings or resident evidence. Preview listings are not accommodation offers and cannot receive contact requests or resident submissions.

## Historical project state
The local MVP is runnable. Git history records the database foundation, application workflows, verification and final handoff. The source archive includes every tracked application file. Runtime data, private evidence, session secrets and the Git directory are excluded from the archive.

## Completed modules
- [x] Flask/Jinja application, persistent SQLite database, bootstrap schema and five read-only Bangalore Preview listings.
- [x] Student and owner registration, password hashing, signed sessions, CSRF checks, per-account/IP login throttling, profile updates and role dashboards.
- [x] Search across cities, locality recommendations, current-location search, manual distance origins, rent/facility/distance/trust filtering and sorting.
- [x] Owner-managed properties, image upload, room availability, edit re-verification and public owner contact.
- [x] Separate residency evidence storage, manual admin approval, per-PG review eligibility and one review per resident per listing.
- [x] Food and safety subratings, deposit reporting, moderated reviews and labelled feedback summaries.
- [x] Verified resident photo updates, dates, photo/information reports and admin resolution.
- [x] Evidence-derived Trust Scores with equal weights, minimum evidence threshold, category breakdown and public scoring guide.
- [x] Featured visibility managed independently of scoring. Three-way comparison and locality-adjusted value-for-money recommendation.
- [x] Admin management of users, listing visibility, residency, reviews, reports and featured state.
- [x] Desktop, tablet and mobile layouts, local fonts/images, setup guide, environment template and tracked source archive.
- [x] Optional server-side AI request implementation, aggregate-only payload and graceful fallback.

## Historical verification and fixes
- Five integration tests passed on the final source. These use fresh SQLite files and exercise all three roles, denied permissions, hidden evidence, invalid and valid images, review approval/revocation, food and safety values, deposit reporting, search/sort/filter, comparison, photo recency and insufficient evidence. Changing featured status preserves the score.
- Chrome checks passed at widths of 320, 390, 768 and 1440 pixels. They cover seven public routes, role dashboards, login/logout, home tabs, working assets, search and geolocation. No page-level horizontal overflow was observed.
- A separate 390-pixel browser test passed through real owner creation and admin publication, student signup, residency approval, review moderation, upload/report/removal, and permission-denied manual location selection. It uses its own temporary data.
- Verified fresh non-demo admin bootstrap with no sample listings. The app refuses to open a demo database with demo mode disabled.
- Fixed demo photo provenance by bundling distinct illustrations for owner photographs and resident-update fixtures. Fixed stale hidden listings occupying comparison slots. Fixed singular room wording.
- The mobile test harness initially matched both an upload control and its submit button. Its permission-denial simulation also initially returned a callable. Both test harness issues were corrected and the complete scenario passed. An attempted WOFF2 font fetch returned another format, so the final build uses the bundled, licensed variable TTF.
- No known failing application tests at handoff.

## Historical external-service limitations
Live OpenAI summarization has no credentialed test in this environment. Missing credentials and provider failures return the recorded-data summary. Simulated success and timeout are tested. Browser geolocation was tested with controlled coordinates and a permission-denied simulation. Device GPS and email delivery depend on the user's browser and mail client. Demo contact addresses are illustrative.
Production hosting, HTTPS configuration and real-world verification operations belong to deployment. This deliverable runs locally. No hosted production rollout has been performed.

## Historical continuation procedure
1. Open this directory as the project root. Read AGENTS.md and README.md. Check `git status --short` and `git log -4 --oneline`. Inspect existing routes and schemas before editing.
2. Install requirements.txt in a virtual environment. Run `python app.py` and open http://127.0.0.1:5128. Look up the three demo logins in README.md. Local data persists under instance/ unless NESTLY_DATA_DIR is set.
3. Run `python -m unittest -v test_nestly`. For browser verification, install Playwright and Chrome. Run `python browser_check.py` against a clean seeded server, and `python browser_workflow.py` for an isolated cross-role scenario. Tests that assert fixture counts expect the original sample state.
4. For database changes, keep schema.sql compatible with fresh installs and provide an explicit upgrade for existing databases. Preserve users, uploads, role checks and review provenance. Never reseed a live database.
5. Consult .env.example for environment variable names and README.md for their meanings, production bootstrap and backup details. Set variables on the server. Keep keys and runtime files out of Git.
6. After each feature, rerun the affected workflows, document any failed or unverified behavior here and commit the working change. Continue the existing codebase.

## Historical directory and account improvements
Added saved homes, owner-specific feedback, separate residency and review activity, evidence links, unified search, room preferences, current filter counts, mobile comparison rows and profile navigation. Local migration retires only old known fictional evidence and rotates starter account passwords. Integration fixtures now live in the test suite.

## Historical continuation review — 2026-12-03
- Inspected the existing Flask application, templates, SQLite/PostgreSQL schemas, test suite, Git history, local Vercel project link, and pending working-tree edits. No PROJECT_SPEC.md existed; it now records verified functionality and limitations.
- Local test results: `python -m unittest -v test_nestly` passed all five tests; `python browser_workflow.py` passed its owner, admin, resident evidence, review, upload, reporting, and distance workflow.
- Fixed the browser test's wait for autosubmitted comparison selections, used a stable search-field selector, and waited for fonts before responsive measurements. `python browser_check.py` passed at 360, 390, 768, 1024, 1440, and 1920 pixels. All public routes, tabs, geolocation, and all three role dashboards were exercised at those widths. Added an app favicon after the browser run found a missing `/favicon.ico`.
- Checked the local demo account password hash and corrected README.md: demo passwords are generated into the ignored `preview.key`, and fixture reviews/residency rows are illustrative rather than Trust Score evidence.
- `python build.py` completed locally. A temporary local app was opened and visually inspected at desktop and 360-pixel widths. No layout overflow was found in the six-width browser checks.
- Secret scan of publishable worktree files found no actual credentials; only test-only password literals matched the broad credential pattern. `.env`, local SQLite data, instance files, and Vercel metadata are excluded from Git.
- Current production status: **not deployed**. The Vercel project `nestlypg` is linked locally and the Vercel CLI is authenticated, but it has no deployments and no production environment variables. Production PostgreSQL is not configured. The repository has no Git remote; GitHub CLI is not installed. A public repository search found no `md-suleiman/nestly` repository. Opening `https://nestlypg.vercel.app` returned Vercel `404 DEPLOYMENT_NOT_FOUND`.
- Manual prerequisites to finish release: create or select the public GitHub repository `nestly` and authenticate Git operations; provision a PostgreSQL database; securely add `DATABASE_URL`, `NESTLY_SECRET_KEY`, `NESTLY_ADMIN_EMAIL`, and `NESTLY_ADMIN_PASSWORD` to Vercel Production; connect the GitHub repository to the Vercel project and deploy from `main`. Then test `https://nestlypg.vercel.app`, including production migrations, persistence, uploads, and role permissions.
- PostgreSQL behavior, live AI summarization, and production deployment remain unverified. Demo listings and accounts remain fictional; do not treat them as real resident evidence.

## Historical release checkpoint — 2026-12-04
- Copilot's source tree at ff80391 was verified unchanged. The six historical commits on the public main branch were reconstructed to remove a retired shared preview password and keep contributor email private. The equivalent release commit is 4778cfd. The original master branch is local only. Push main explicitly.
- GitHub publication was verified anonymously at https://github.com/md-suleiman/nestly with public visibility and main as its default branch. Vercel project nestlypg is connected to that repository and production branch. The project has nestlypg.vercel.app assigned and verified.
- Re-ran all five integration tests, both Chrome scripts and the local asset build. All passed, including the six specified widths. Ran the production build twice against a private throwaway PostgreSQL schema and exercised owner, admin and resident workflows including evidence and image persistence there. This verifies PostgreSQL locally.
- Vercel Production has encrypted NESTLY_SECRET_KEY, NESTLY_ADMIN_EMAIL and NESTLY_ADMIN_PASSWORD settings. The administrator identifier uses the project owner's local Git author email. The bootstrap login was saved in a Windows-user-encrypted file in the ignored instance directory for local operator access. It is excluded from the deployment and repository.
- Release dependency: Vercel requires account-holder acceptance of Neon's marketplace terms before provisioning the free database. DATABASE_URL has not been supplied. At this checkpoint the assigned domain returned HTTP 404. Production browser/database acceptance is pending.
- Continue from main after the owner completes the Vercel Neon terms screen. In this linked checkout run: vercel integration add neon --plan free_v3 --name nestlypg-db --metadata region=sin1 --metadata auth=false --environment production --no-env-pull --non-interactive. Verify DATABASE_URL appears by name with vercel env ls production. If the owner prefers an existing PostgreSQL service, configure its TLS connection string as a sensitive production DATABASE_URL through Vercel.
- Deploy the clean main revision with vercel deploy --prod. Inspect the build through Ready, confirm the production alias, then exercise public discovery, signup, login, profiles and private role workflows against the real URL. Keep fictional residency and review records out of the public catalogue. Update this handoff and the project spec once live checks pass.

The push of 8fb813c triggered a Vercel Production build automatically. Vercel cloned main, installed Python dependencies and ran build.py. It stopped in postgres.migrate() with KeyError for DATABASE_URL. The domain returned HTTP 404 before promotion. Once the database is connected, redeploy the latest main revision and verify the actual website.

## Historical UI release — 2026-12-04
The shared navbar now uses an outlined profile icon with separate profile/name actions. Scoring stays inside listing cards and details. Recommended PGs, locality shortcuts, a counted filter panel and active criteria replace the previous discovery controls. Comparison uses explicit add/remove actions, refreshed listing records, availability and approved review counts. Removed the price multiplier and preferred-locality section.
Six integration tests, the cross-role Chrome workflow and all six responsive Chrome widths passed. Browser checks exercised outside-click/Escape, locality filters, clearing, and a database rent change reaching the comparison without manual refresh. The local build completed. Vercel provisioned the free Neon database nestlypg-db in Singapore and attached DATABASE_URL to Production. Existing production credentials were preserved.

## Historical catalogue restoration — 2026-12-04
- Restored the five original Bangalore examples as an idempotent production catalogue: Aster House, The Maple Residence, Olive Grove PG, Campus Corner and Cedar House. The PostgreSQL migration creates only a disabled reserved catalogue owner, preserves existing non-sample records, and stops on unapproved demo data rather than deleting it. Sample PGs are read-only, excluded from admin/owner operations and resident evidence, and always show insufficient Trust Score data.
- Restored the earlier Value for Money comparison and preferred-locality control. The index is Trust Score × 1,000 ÷ monthly rent, with a 10% locality match multiplier. It recommends only when at least two selected homes have valid scores and there is a unique leader; live comparison refresh behavior remains enabled.
- Updated README.md and expanded tests to cover sample idempotency/isolation, read-only routes, the restored formula and all five homepage listings.
- Verification on the final source: `python -m unittest -v test_nestly` passed all nine tests; `python browser_workflow.py` passed the cross-role owner/admin/student workflow; `python browser_check.py` passed at 360, 390, 768, 1024, 1440 and 1920 pixels and asserted all five homepage homes; `python build.py` completed.
- Pushed the code changes to public GitHub `main` as `cf695f6` and `2acd23a`, then recorded this handoff in `366140b`. The latest deployment of main commit `366140b` is Ready at `nestlypg-gvtqi19dg`, aliased to https://nestlypg.vercel.app. Deployment logs show the production build and migration completed.
- Live verification: `/`, `/explore`, `/compare` and `/trust` returned HTTP 200. All five sample homes appeared on the homepage. Browser checks exercised the Peenya search, rent filter, sample detail and all five Trust Score categories, adding three homes to comparison, Value for Money disclosure and a 360-pixel viewport with no horizontal overflow. The production database returned the seeded examples with no fabricated resident reviews or scores. Production environment variable names for DATABASE_URL and the three existing Nestly credentials were present; secret values were not read or changed.
- Limitations: These five properties are explicitly illustrative and are not accommodation offers. They have no genuine resident evidence, so no Trust Score or Value for Money recommendation is available for them. Real owner/resident/admin workflows were exercised locally; no new production user or resident records were created in this release. Optional live AI-provider behavior remains dependent on its separate credentials.
- No manual Vercel/Neon account-owner action is currently required. Continue to keep real resident evidence, accounts and owner listings separate from the illustrative catalogue.

## Historical live production verification — 2026-12-04
Vercel built main commit be01ed7, ran the PostgreSQL migration, reported Ready, and promoted the Flask function in Singapore to https://nestlypg.vercel.app. The previous DATABASE_URL failure is resolved. The existing GitHub main integration and production bootstrap credentials remain in place.
The production browser check passed public navigation, search and filters at 360, 390, 768, 1024, 1440 and 1920 pixels. Real student signup/login/logout, profile editing across sessions, owner signup, pending PG creation with an image, admin login, private image retrieval, rejection and subsequent owner visibility all passed against production PostgreSQL. The student could not access owner creation. No unexpected browser/server errors appeared in that run.
Production has no genuine public listings yet. Populated PG details, verified reviews, Trust Score calculations and populated comparison were verified using isolated data; their empty public states are expected until real homes are approved. No test resident evidence was published. Both disabled QA accounts, their rejected draft and its image were removed in one constrained transaction.
Continue from GitHub main. Run the integration suite and both Chrome scripts, scan proposed commits, push main, wait for the corresponding production build to reach Ready, and test the assigned domain. Production database and env setup are complete. Live AI-provider operation remains optional and unverified.

## Historical visual polish — 2026-12-04
- Added a thin, Nestly-themed scrollbar for Firefox and WebKit browsers, including a subtle hover/active state and reduced-motion handling. Kept native scrolling enabled.
- Made the discovery control read “Filter PGs” and exposed the active filter count accessibly. Replaced malformed loading ellipses.
- Constrained PG cards and cover images to their grid width. The responsive browser check now waits for dashboard assets and layout to settle and closes its temporary SQLite connection explicitly.
- Verification on the current source: `python -m unittest -v test_nestly` passed all six tests; `python browser_workflow.py` passed its owner/admin/student listing, evidence, review, upload/report, and distance flows; `python browser_check.py` passed all six target widths (360, 390, 768, 1024, 1440, 1920); `python build.py` completed.
- Pushed to public `main` as `929f008`. The existing `nestlypg` Vercel production deployment is Ready at `nestlypg-es4lre484-md-suleimans-projects.vercel.app`, with `https://nestlypg.vercel.app` assigned.
- Opened the live site in Chromium: the homepage and Trust Score guide rendered; Explore accepted a rent filter, showed an active count, and cleared it; the directory accurately returned zero homes. The live Trust guide computed a thin scrollbar, transparent track, muted thumb, retained vertical scrolling, and no horizontal overflow at the tested viewport. The production `/explore` response returned HTTP 200.
- Production PostgreSQL and encrypted Vercel environment configuration remain in place. The catalogue has no genuine public listings until real owners submit properties and admins approve them; no sample evidence was published. No manual account-owner action is pending.
