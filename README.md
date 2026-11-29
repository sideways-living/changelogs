# Sideways Living product histories

Reviewed public product descriptions, guides and development/release histories for sideways.living. No application source, private evidence or user data belongs here.

Edit `apps/<product-id>.json` as part of each product update. Preserve existing stable IDs and original dates. Use `kind: release` only when publication is evidenced; use `development` for implementation work. Honor every user-excluded feature throughout the full history. Keep source evidence private. Never copy raw commit logs into this repository.

Run `python3 publish.py` to validate and generate `index.json`. GitHub Actions validates on main-branch updates and runs hourly to import allowlisted public distribution releases. The website fetches this feed with a bundled fallback. The separate Mac collector publishes reviewed per-product manifests every 15 minutes while the Mac is awake.

Historical coverage describes the surviving evidence. Module-level summaries reflect file-change metadata and source descriptions; missing detailed narratives and platform-archived messages are explicitly identified. No claim of undocumented commencement or lost feature details is made.
