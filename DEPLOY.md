# Deploy AgentViewAR

End-to-end deployment guide. Everything code-side is done; this doc is the
checklist of things only **you** can do (account creation, API keys, DNS).

---

## 0. Prerequisites (5 min)

Install these on your Mac if you don't have them:

```bash
brew install flyctl                              # Fly.io CLI
# Already have: docker, git, python
```

You'll need accounts on:

| Service      | What for                          | Free tier?                    |
|--------------|-----------------------------------|-------------------------------|
| Fly.io       | Hosting (single Docker container) | Yes (~$5 in credit)           |
| Neon         | Postgres for session persistence  | Yes (3 GB, 1 always-on DB)    |
| Groq         | Whisper STT API key (already have)| Yes                           |
| ASI:One      | LLM API key (already have)        | Yes                           |
| Twilio       | TURN server (only when video fails for some users) | $1 free, then pay-as-you-go |

---

## 1. Provision Postgres on Neon (5 min)

1. Sign up at https://neon.tech.
2. Create a project. Region: pick close to your Fly region (e.g. `us-west-2`).
3. On the project dashboard, copy the **pooled** connection string.
   It looks like: `postgres://USER:PASS@ep-xxx-pooler.us-west-2.aws.neon.tech/neondb?sslmode=require`
4. Save it for step 3.

You don't need to run any SQL yourself — `backend/db.py` applies `schema.sql`
on first boot.

---

## 2. Pick interviewer password + JWT secret

```bash
# Generate a strong JWT secret
openssl rand -hex 32
# → e.g. 4a3f9c1e0b2d8f7a6c5b4d3e2f1a0987654321fedcba0987654321fedcba0987

# Pick a password to share with your interviewers
# (anything ≥ 16 chars, doesn't need to be memorable since they'll save it once)
```

Save both for step 3.

---

## 3. Deploy to Fly.io (10 min)

```bash
cd /Users/ishneetkaurchadha/Desktop/fetch/InterVIew-AR-Calhacks2025

fly auth login                  # opens browser
fly launch --no-deploy          # KEEP existing fly.toml when prompted
                                # KEEP the app name 'agentview-ar' or pick your own
                                # NO to Postgres (we're using Neon)
                                # NO to Redis
```

Set every secret in one call (replace placeholders):

```bash
fly secrets set \
  GROQ_API_KEY='gsk_...' \
  ASI_ONE_API_KEY='...' \
  DATABASE_URL='postgres://USER:PASS@ep-xxx-pooler.../neondb?sslmode=require' \
  INTERVIEWER_PASSWORD='your-strong-password' \
  AUTH_SECRET='paste-the-openssl-output-here' \
  ALLOWED_ORIGINS='https://agentview-ar.fly.dev' \
  DEMO_MODE='false'
```

> If you renamed the Fly app, update `ALLOWED_ORIGINS` to match the actual
> hostname Fly assigned (`fly status` shows it).

Deploy:

```bash
fly deploy
```

Wait ~2 min for the build + boot. Then:

```bash
fly logs              # watch for "DB ready" + "Auth ENABLED"
fly open              # opens https://<your-app>.fly.dev in your browser
```

You should land on the marketing page → click "Live Session" → see the
interviewer **sign-in screen**. Use the password from step 2.

---

## 4. Smoke test the full flow (5 min)

1. Sign in → click **Create session**.
2. The candidate link is auto-copied; open it in **a different browser** (or
   incognito window) — this simulates the candidate.
3. Tick the consent checkbox → **Join session**.
4. Allow camera + mic.
5. Back on the interviewer tab, you should see the candidate's video and
   live HUD updates appear.
6. Click **End session** on the interviewer tab.
7. Open `/desktop/review.html` → your session should appear with the
   transcript and HUD timeline.

If any step fails, check `fly logs` — every meaningful error is logged.

---

## 5. (Optional, ~10 min) Add TURN for problem networks

Without TURN, ~20% of candidates on corporate / hotel / symmetric-NAT
networks will fail to connect video. Skip this until someone reports it; the
fix is one secret rotation.

1. Sign up at https://www.twilio.com.
2. Create a project, find your **Account SID + Auth Token**.
3. Either:
   - **Quick option**: use static credentials from
     https://www.twilio.com/console/voice/network-traversal-service
   - **Better**: add a backend route that calls Twilio's
     [Token API](https://www.twilio.com/docs/stun-turn/api) for short-lived
     creds (~30-line follow-up I can write when you want it).

For the quick option:

```bash
fly secrets set \
  TURN_URL='turn:global.turn.twilio.com:3478?transport=udp,turn:global.turn.twilio.com:3478?transport=tcp,turns:global.turn.twilio.com:5349?transport=tcp' \
  TURN_USERNAME='your-twilio-username' \
  TURN_CREDENTIAL='your-twilio-password'
```

The frontend picks these up automatically via `/ice-servers`.

---

## 6. (Optional) Custom domain

```bash
fly certs create interview.yourcompany.com
# Then add the CNAME record Fly tells you to add at your DNS provider.
# Once cert is issued:
fly secrets set ALLOWED_ORIGINS='https://interview.yourcompany.com'
fly deploy
```

---

## Operations cheat-sheet

```bash
fly logs                        # tail logs
fly status                      # machine health
fly ssh console                 # shell into the running container
fly secrets list                # what's set (values hidden)
fly scale memory 1024           # bump RAM if Bureau gets OOM-killed
fly restart                     # restart without redeploying

# Postgres ops
psql "$DATABASE_URL"            # connect locally
# Tables: sessions, transcripts, hud_events
```

---

## What's NOT done (and probably fine for v1)

- **Per-user accounts.** One shared password covers your whole team. Migrate
  to Clerk/Supabase Auth when you have >5 interviewers or need audit trails.
- **Audio recording storage.** We persist transcripts but not raw audio. Add
  S3/R2 + a write hook in `audio_processor` if you need it.
- **Multi-session-at-once.** The audio + HUD pipelines are single-tenant —
  one live interview at a time per Fly machine. Run two machines for two
  concurrent sessions, or refactor `transcript_queue` to be session-keyed.
- **Rotating TURN credentials.** Static creds work fine; rotate them every
  few months. If you scale up, switch to Twilio's token API.
- **Rate limiting.** Anyone with the public URL can hammer `/auth/login` to
  brute-force the password. Add `slowapi` or put Cloudflare in front when
  this matters.
