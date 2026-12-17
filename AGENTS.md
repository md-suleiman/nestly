# Nestly contributor instructions

Read README.md and HANDOFF.md before changing the application. Check the current Git status first and preserve unrelated edits, runtime data and history.

## Application conventions
- Keep the Flask/Jinja application server-rendered. Reuse its routes, templates, validation helpers and database access patterns.
- Authorize every mutation on the server. Keep CSRF checks, role checks and owner-to-listing checks in place; frontend visibility is not authorization.
- Use the portfolio fallback only while no public genuine listings exist. Never enable shared local accounts or role switching in production. Keep all portfolio activity isolated from genuine tables and never label fictional reviews verified.
- Use portfolio_data.py for read-only homes, portfolio_reviews.py for dated fictional reviews, portfolio.py for visitor state, and the existing inventory offer logic for pricing.
- Genuine Trust Scores must use approved, listing-specific resident data only. Featured placement must not enter score calculations.
- Keep ownership documents and resident evidence private to administrators. Validate and re-encode uploaded images; do not trust filename extensions or browser MIME types.
- SQLite is the local/test backend; PostgreSQL is the hosted backend. Keep both schemas and their migration behavior aligned. Do not copy local runtime data to production.
- Keep booking requests separate from confirmed stays and independently verified residency. Owner records never transfer funds. Do not enable payment processing or complex chat.
- Use housing.sql for the shared migration and inventory.py for derived availability. Preserve the live-bed constraint, writer lock, immutable booking terms and ownership checks.

## Verification
Run the isolated tests from this directory:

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

The browser checks use temporary databases and cover responsive layouts and cross-role workflows. They require Playwright and Chrome. Do not claim PostgreSQL or production behavior is verified unless it was tested against the actual configured service.

Update README.md, PROJECT_SPEC.md and HANDOFF.md when implementation status or setup changes. Record unverified external integrations and deployment blockers explicitly. Commit each completed working milestone without including instance data, credentials, uploads or other secrets.

Keep private browser simulations separate from real records and the shared workspace. Run browser_customer.py only with disposable local accounts for its genuine-property journey.

Keep shared practice accounts restricted to private workspace updates and Preview favourites. Exclude practice records from public reviews, analytics and Trust Scores. Run the comparison scroll and no-JavaScript checks after any comparison change.
