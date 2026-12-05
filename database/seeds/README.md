# Seeds

Platform + verified-rule seed data lives as inspectable JSON in
`backend/vmip/platform_intelligence/rules/*.json` (one file per marketplace,
each carrying its official sources, verification status and last-verified date).

Load it with:

    python scripts/seed_db.py

Seeding is idempotent (upsert by stable rule_id / source id), so it is safe to
re-run after editing a rule file. No fabricated metrics are seeded — only
technical/policy requirements with official source URLs.
