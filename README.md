# AI Digest

Agregator automat de noutăți AI, **tips & tricks** și unelte, cu accent pe **Claude și Claude Code**.
Construit după modelul `cyber-digest`, cu surse complet diferite (159 de feed-uri verificate, inclusiv România, UE și Gemini/Google) și regenerat **la fiecare 3 ore**.

## Ce produce
- `index.html` – dashboard (GitHub Pages): filtre Claude / Tips / Unelte / Noutăți, căutare, temă dark/light.
- Email zilnic (la prima rulare după 08:00 ora României) – opțional, necesită secretele SMTP.
- Notificări push ntfy pentru anunțuri importante despre Claude (fără release-uri) – opțional, `NTFY_TOPIC`.

## Surse (`ai_sources.py`)
Claude/Anthropic (blog, engineering, research, YouTube, release-uri Claude Code / Agent SDK / MCP, status) ·
practicieni (Simon Willison, Armin Ronacher, Harper Reed, Karpathy, Raschka, Lilian Weng, Hamel Husain…) ·
newslettere (Latent Space, Interconnects, Import AI, Smol AI News, TLDR AI…) ·
laboratoare (OpenAI, Google, Microsoft Research, Apple ML, HF, Mistral…) ·
unelte (Cursor, Codex CLI, Gemini CLI, Ollama, LangChain, JetBrains…) · presă tech · Hacker News / Lobsters.

Fiecare sursă are `priority`, iar `hint` / `filter` / `long` / `release` controlează categoria, filtrarea pe AI și fereastra de timp (48h, respectiv 7 zile).
Pentru a adăuga o sursă, adaugă un rând în `ai_sources.py` și rulează `python -m unittest discover -s tests`.

## Rulare locală
```
pip install -r requirements.txt
python ai_digest.py          # generează index.html
python -m unittest discover -s tests
```

## Pe GitHub
1. Settings → Pages → Source: **GitHub Actions**.
2. (Opțional) Secrets: `SMTP_SERVER`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_TO`, `NTFY_TOPIC`.
3. Actions → *AI Digest* → Run workflow. Apoi rulează singur la 3 ore (cron `23 */3 * * *`, UTC).

## Breșe și scurgeri de date (`breach_sources.py`)
Filă separată „Breșe”: ransomware.live (victime *revendicate*, max. 15), Ransomnews, Have I Been Pwned (breșe verificate),
DataBreaches.net, The Record și Comparitech (ultimele două doar pentru articolele cu termeni de breșă).
Fiecare incident are eticheta **REVENDICAT** (declarația atacatorilor) sau **CONFIRMAT** (confirmat de companie/sursă);
incidentele din **România** primesc bonus de scor. Sursele sunt doar text/agregatoare: nu se accesează niciodată infrastructura atacatorilor.
BleepingComputer, The Hacker News, Krebs, DNSC și CISA lipsesc intenționat: sunt deja în `cyber-digest`.
Notă: monitorizarea propriilor e-mailuri/domenii în HIBP cere cheie API și nu se potrivește unui repo public.

## Cum se ordonează
`scor = 0.8 × prioritatea sursei + bonusuri` (Claude, „claude code”, tips în titlu, cuvinte de anunț, noutate).
Sursele oficiale câștigă în fața postărilor din comunitate; maxim 8 articole per sursă (2 pentru release-uri).


## Ieșiri
`index.html`, `out/digest_latest.{md,json}` (breșele separate: confirmate / revendicate) și `out/sources_status.json`
(starea fiecărei surse din ultima rulare: ok, pe rezervă, eșuată). Toate sunt publicate pe Pages.

## Verificarea surselor
`python check_sources.py` descarcă fiecare sursă exact ca aplicația și raportează: HTTP/rețea, `NU_E_XML` (HTML/blocat), `XML_INVALID`, `GOL` și `INVECHIT`.
Pragurile de „învechit” depind de tip: release-uri > 60 zile, surse zilnice > 7 zile, bloguri/newslettere (`long`) > 120 zile; suprascriere cu `max_age_days`.
Rulează automat luni (`.github/workflows/source-health.yml`), pune raportul în rezumatul job-ului și deschide/actualizează un issue „Surse moarte sau pe rezervă” (se închide singur când totul revine la normal).
Sursele blocate pe IP-uri de datacenter au `fallbacks` (feed alternativ, apoi Google News `site:`); cererile sunt limitate per gazdă (`HOST_LIMITS`) ca să nu declanșeze rate-limit.

## Surse românești și Google News
Sursele cu `gnews: True` sunt fluxuri Google News: titlul „X - Editor” se curăță (editorul apare pe card), iar titlurile trunchiate se deduplică față de sursa primară.
Filtrul `ai_ro` / termenii RO pentru breșe ignoră diacriticele; „ai” singur nu contează (în română înseamnă „tu ai”).
