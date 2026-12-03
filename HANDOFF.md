# Nestly handoff
## Foundation
Empty workspace inspected. The project uses Flask, server-rendered Jinja, SQLite, Pillow and progressively enhanced HTML forms. Database setup lives in schema.sql. Demo seeding and score calculations live in model.py. Runtime files belong in instance/. See README.md for environment and execution instructions.
## Stage tracker
- In progress: database, demo fixtures, trust calculations.
- Pending: public discovery, authentication, owner/student/admin workflows and end-to-end verification.


## Public discovery, authentication and management modules
Implemented server-rendered public discovery, geolocation, manual distance origin, comparison and role dashboards. Completed evidence-gated reviews and photo uploads, approval queues, deposit reports, owner edits and report moderation. Core workflows await automated integration and browser testing. No AI credential detected, so review summaries use recorded data.

## Integration verification
Five isolated integration tests passed. They cover public pages, search, sorting, comparison, fresh student and owner registration, sessions, profile changes, private evidence access, validation, approval and rejection, food and safety subratings, deposit disputes and delays, reporting, image validation, review and photo provenance, and score recomputation. Added aggregate-only AI support with tests for missing credentials, simulated success and simulated timeout. No live API key was available.
