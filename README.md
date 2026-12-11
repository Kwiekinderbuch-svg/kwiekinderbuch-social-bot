# K wie Kinderbuch – Social-Media-Automatisierung

Automatisierter Workflow für **Instagram (`@k_wie_kinderbuch`)** und **Pinterest (`@kwiekinderbuch`)** mit geführter **Telegram-Erstellung & Freigabe** sowie **Amazon-DM-Automation** – komplett ohne laufende Server- oder API-Grundkosten.

## Architektur
- **Telegram-Wizard & Meta-Webhook:** `worker/` (Cloudflare Worker + KV `STATE_KV`)
- **Flyer-Design-Engine & Audit:** `src/` (Pillow `4:5` Karussells/Einzelbilder + `2:3` Pinterest Pins + FFmpeg `9:16` Reels)
- **Wissensbasis & Produktdaten:** `config/brand_knowledge.json` & `config/books.json` (strikte Faktenbindung, keine Halluzinationen)
- **Medien-Hosting & Link-in-Bio:** `docs/` über GitHub Pages (`https://kwiekinderbuch-svg.github.io/kwiekinderbuch-social-bot/`)
- **Workflows:** `.github/workflows/render_draft.yml`, `publish_draft.yml`, `scheduled_publish.yml`

## Erforderliche Secrets (niemals ins Repo committen!)
### Cloudflare Worker (`kwiekinderbuch-social-worker`)
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_ALLOWED_USER_ID`
- `TELEGRAM_WEBHOOK_SECRET`
- `GITHUB_PAT` (Fine-Grained PAT für `repository_dispatch`)
- `META_VERIFY_TOKEN`
- `META_ACCESS_TOKEN`
- `META_IG_USER_ID`

### GitHub Actions Secrets (`Settings -> Secrets and variables -> Actions`)
- `TELEGRAM_BOT_TOKEN`
- `GEMINI_API_KEY` (Google AI Studio Free Tier)
- `META_ACCESS_TOKEN`
- `META_IG_USER_ID`
- `PINTEREST_ACCESS_TOKEN`
