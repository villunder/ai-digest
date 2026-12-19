"""
Surse pentru secțiunea „Breșe & scurgeri de date”. Verificate la 19 dec. 2026.

Include și surse care se suprapun cu cyber-digest (BleepingComputer, The Hacker News, Krebs, DNSC, CISA), la cererea explicită; dedup-ul pe link/titlu elimină dublurile.
Sunt doar agregatoare/jurnaliști care publică TEXT despre incidente: nu se accesează niciodată
infrastructura atacatorilor (ransomware.live este un intermediar care listează revendicările).

Câmpuri suplimentare față de ai_sources.py:
  hint   : "breaches"           -> articolele merg în secțiunea Breșe
  status : "claimed"|"confirmed" -> starea implicită a incidentelor din sursă
           (ransomware.live = revendicare a atacatorilor; HIBP = breșă verificată)
  parse  : "ransomware_live"    -> normalizează titlul „<grup> has just published a new victim : <victimă>”
  filter : "breach"             -> păstrăm doar articolele care conțin termeni de breșă/scurgere
  fallbacks : [url, ...]        -> rezerve încercate în ordine dacă URL-ul principal eșuează (ex. blocat pe IP-uri de datacenter);
                                   URL-urile news.google.com sunt tratate automat ca Google News
  gnews  : True                 -> flux Google News: titlul „X - Publisher” se curăță, iar editorul devine „publisher”
  cap    : maxim de articole afișate din sursă
"""

BREACH_SOURCES = [
    {"name": "Ransomware.live - victime revendicate", "url": "https://www.ransomware.live/rss.xml", "priority": 70,
     "hint": "breaches", "status": "claimed", "parse": "ransomware_live", "cap": 15},
    {"name": "Ransomnews", "url": "https://ransomnews.com/feed", "priority": 85, "hint": "breaches", "long": True},
    {"name": "Have I Been Pwned - breșe noi", "url": "https://feeds.feedburner.com/HaveIBeenPwnedLatestBreaches",
     "priority": 90, "hint": "breaches", "status": "confirmed", "long": True},
    {"name": "DataBreaches.net", "url": "https://databreaches.net/feed/", "priority": 80, "hint": "breaches", "long": True},
    {"name": "The Record - breșe", "url": "https://therecord.media/feed", "priority": 75, "hint": "breaches",
     "filter": "breach", "long": True},
    # --- România & UE (oficial + presă) ---
    {"name": "DNSC - alerte (România)", "url": "https://dnsc.ro/feed", "priority": 95, "hint": "breaches", "status": "confirmed", "long": True},
    {"name": "EDPB - protecția datelor (UE)", "url": "https://www.edpb.europa.eu/feed/news_en", "priority": 70, "hint": "breaches", "filter": "breach", "long": True},
    {"name": "Atacuri cibernetice în România (Google News)", "url": "https://news.google.com/rss/search?q=atac+cibernetic+OR+scurgere+de+date+OR+ransomware&hl=ro&gl=RO&ceid=RO:ro", "priority": 45, "hint": "breaches", "gnews": True, "filter": "breach", "cap": 8},
    {"name": "ANSPDCP / GDPR România (Google News)", "url": "https://news.google.com/rss/search?q=ANSPDCP+OR+%22Autoritatea+de+Protec%C8%9Bie+a+Datelor%22&hl=ro&gl=RO&ceid=RO:ro", "priority": 50, "hint": "breaches", "gnews": True, "long": True, "cap": 6},
    {"name": "Breșe în Europa (Google News)", "url": "https://news.google.com/rss/search?q=data+breach+Europe&hl=en&gl=GB&ceid=GB:en", "priority": 45, "hint": "breaches", "gnews": True, "filter": "breach", "cap": 8},
    # --- Incidente și vulnerabilități (surse consacrate; se suprapun cu cyber-digest) ---
    {"name": "BleepingComputer", "url": "https://www.bleepingcomputer.com/feed/", "priority": 82, "hint": "breaches", "filter": "breach"},
    {"name": "The Hacker News", "url": "https://feeds.feedburner.com/TheHackersNews", "priority": 78, "hint": "breaches", "filter": "breach"},
    {"name": "Krebs on Security", "url": "https://krebsonsecurity.com/feed/", "priority": 80, "hint": "breaches", "filter": "breach", "long": True},
    {"name": "CISA - advisories", "url": "https://www.cisa.gov/cybersecurity-advisories/all.xml", "priority": 75, "hint": "breaches", "filter": "breach", "fallbacks": ["https://news.google.com/rss/search?q=site:cisa.gov&hl=en&gl=US&ceid=US:en"]},
    # --- Jurnalism de securitate (filtrat pe termeni de breșă) ---
    {"name": "SecurityWeek", "url": "https://www.securityweek.com/feed/", "priority": 76, "hint": "breaches", "filter": "breach"},
    {"name": "Dark Reading", "url": "https://www.darkreading.com/rss.xml", "priority": 72, "hint": "breaches", "filter": "breach"},
    {"name": "CyberScoop", "url": "https://cyberscoop.com/feed/", "priority": 72, "hint": "breaches", "filter": "breach"},
    {"name": "Infosecurity Magazine", "url": "https://www.infosecurity-magazine.com/rss/news/", "priority": 68, "hint": "breaches", "filter": "breach"},
    {"name": "Security Affairs", "url": "https://securityaffairs.com/wordpress/feed", "priority": 66, "hint": "breaches", "filter": "breach"},
    {"name": "The Register - Security", "url": "https://www.theregister.co.uk/security/headlines.atom", "priority": 64, "hint": "breaches", "filter": "breach"},
    {"name": "Troy Hunt", "url": "https://www.troyhunt.com/rss/", "priority": 72, "hint": "breaches", "filter": "breach", "long": True},
    # --- Reglementare (FR) ---
    {"name": "CNIL - protecția datelor (FR)", "url": "https://www.cnil.fr/en/rss.xml", "priority": 66, "hint": "breaches", "filter": "breach", "long": True},
    # --- Threat intel / cercetare (apar doar când vorbesc despre breșe, ransomware, scurgeri) ---
    {"name": "Unit 42", "url": "https://unit42.paloaltonetworks.com/feed/", "priority": 62, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "Cisco Talos", "url": "https://blog.talosintelligence.com/rss/", "priority": 62, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "Microsoft Security Blog", "url": "https://www.microsoft.com/en-us/security/blog/feed/", "priority": 60, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "CrowdStrike Blog", "url": "https://www.crowdstrike.com/en-us/blog/feed", "priority": 58, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "SentinelLabs", "url": "https://www.sentinelone.com/labs/feed", "priority": 56, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "Securelist (Kaspersky)", "url": "https://securelist.com/feed/", "priority": 56, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "Google Project Zero", "url": "https://googleprojectzero.blogspot.com/feeds/posts/default", "priority": 58, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "SANS Internet Storm Center", "url": "https://isc.sans.edu/rssfeed.xml", "priority": 56, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    {"name": "Google Cloud - Threat Intelligence", "url": "https://cloudblog.withgoogle.com/topics/threat-intelligence/rss/", "priority": 60, "hint": "breaches", "filter": "breach", "long": True, "cap": 4},
    # --- Google News global ---
    {"name": "Breșe și scurgeri - global (Google News)", "url": "https://news.google.com/rss/search?q=(%22data+breach%22+OR+%22data+leak%22+OR+ransomware)+-%22stock%22&hl=en&gl=US&ceid=US:en", "priority": 45, "hint": "breaches", "gnews": True, "filter": "breach", "cap": 8},
]
