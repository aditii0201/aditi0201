# Profile maintenance

The banner and typing introduction use local SVGs, adapt to light/dark color schemes, and respect reduced-motion preferences. The contribution snake is an animated overlay on the activity grid.

`scripts/update_activity.py` generates the statistics and activity SVGs and replaces only the activity marker block in the README. It does not list private repositories or publish private repository names. It uses the account contribution calendar if accessible to the workflow's repository-scoped token, otherwise a clearly labeled fallback based on recent public events. No fabricated metrics are used.

The refresh workflow is designed to run weekly and on manual dispatch. It commits only when generated content changes. For a manual local refresh, run `python3 scripts/update_activity.py` from the repository; a GitHub token is optional and is never stored in source control.

The roadmap is planned work. The contact section intentionally does not publish a company email address or unconfirmed social links.
