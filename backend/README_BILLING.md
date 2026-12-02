# Auth & Billing Integration Notes

## Current Behavior
- **<= 20 MB**: Free for all users (browser engine for text/DOCX/CSV/JSON/SRT, server streaming for <= 20 MB PDF).
- **20 MB – 2 GB**: Paid (`pass_24h` or `pro_monthly`). Requires Google sign-in + active paid plan in `billing.db`.

## Environment Variables to Enable Live Google Login & Payment
Add these to `/etc/systemd/system/uzbek-alifbo.service` (or an `EnvironmentFile`):

```ini
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=https://matn.hubservis.uz/api/auth/google/callback
ALIFBO_SESSION_SECRET=... # optional; auto-generated in ALIFBO_ARCHIVE_DIR/.session_secret
```

For payment providers (Click / Payme / Uzcard):
1. Implement URL generation inside `build_provider_checkout_url(order)` in `backend/billing.py`.
2. Add your verified provider webhook endpoint in `backend/server.py` and call `activate_order(order_id, provider_tx_id)` once payment succeeds.
