"""
Lista surselor AI Digest. Toate verificate (HTTP 200, conținut proaspăt) la 19 dec. 2026.

Câmpuri:
  name, url, priority (0-100)
  hint    : "claude" | "tools" | "tips"  -> categoria implicită a sursei
  filter  : True -> păstrăm doar articolele care menționează AI (surse generaliste)
  long    : True -> fereastră lungă de 7 zile (surse rare: release-uri, newslettere, bloguri personale)
  release : True -> titlul este doar o versiune; se prefixează cu numele sursei (partea dinaintea „ - ”)
"""

GH = "https://github.com/{}/releases.atom"
COMMUNITY = "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/{}"


def rel(name, repo, priority=70, hint="tools"):
    return {"name": f"{name} - Release-uri", "url": GH.format(repo), "priority": priority,
            "hint": hint, "release": True, "long": True}


SOURCES = [
    # ============ CLAUDE / ANTHROPIC / MCP ============
    rel("Claude Code", "anthropics/claude-code", 100, "claude"),
    rel("Claude Agent SDK Python", "anthropics/claude-agent-sdk-python", 85, "claude"),
    rel("Claude Agent SDK TypeScript", "anthropics/claude-agent-sdk-typescript", 85, "claude"),
    rel("Claude Code Action", "anthropics/claude-code-action", 75, "claude"),
    rel("Anthropic SDK Python", "anthropics/anthropic-sdk-python", 70, "claude"),
    rel("Anthropic SDK TypeScript", "anthropics/anthropic-sdk-typescript", 70, "claude"),
    {**rel("MCP Specification", "modelcontextprotocol/modelcontextprotocol", 80, "claude"), "max_age_days": 240},  # specificația are versiuni datate, rar
    rel("MCP Python SDK", "modelcontextprotocol/python-sdk", 70, "claude"),
    rel("MCP TypeScript SDK", "modelcontextprotocol/typescript-sdk", 70, "claude"),
    rel("MCP Servers", "modelcontextprotocol/servers", 65, "claude"),
    {"name": "Claude Blog", "url": "https://claude.com/blog/rss.xml", "priority": 100, "hint": "claude", "long": True},
    {"name": "Anthropic News", "url": COMMUNITY.format("feed_anthropic_news.xml"), "priority": 96, "hint": "claude", "long": True},
    {"name": "Anthropic Engineering", "url": COMMUNITY.format("feed_anthropic_engineering.xml"), "priority": 95, "hint": "claude", "long": True},
    {"name": "Anthropic Research", "url": COMMUNITY.format("feed_anthropic_research.xml"), "priority": 85, "hint": "claude", "long": True},
    {"name": "Anthropic - YouTube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCrDwWp7EBBv4NwvScIpBDOA", "priority": 80, "hint": "claude", "long": True},
    {"name": "Claude / Anthropic - presă (Google News)", "url": "https://news.google.com/rss/search?q=Anthropic+Claude&hl=en&gl=US&ceid=US:en", "priority": 40, "hint": "claude", "gnews": True, "cap": 6},
    {"name": "Claude Status", "url": "https://status.claude.com/history.atom", "priority": 75, "hint": "claude"},
    {"name": "DEV - Claude Code", "url": "https://dev.to/feed/tag/claudecode", "priority": 60, "hint": "tips"},
    {"name": "DEV - Anthropic", "url": "https://dev.to/feed/tag/anthropic", "priority": 58, "hint": "tips"},
    {"name": "DEV - MCP", "url": "https://dev.to/feed/tag/mcp", "priority": 55, "hint": "tips"},

    # ============ PRACTICIENI: tips & tricks, workflow-uri, opinii (bloguri personale) ============
    {"name": "Simon Willison", "url": "https://simonwillison.net/atom/everything/", "priority": 90, "hint": "tips"},
    {"name": "Armin Ronacher", "url": "https://lucumr.pocoo.org/feed.atom", "priority": 85, "hint": "tips", "filter": True, "long": True},
    {"name": "Harper Reed", "url": "https://harper.blog/index.xml", "priority": 80, "hint": "tips", "filter": True, "long": True},
    {"name": "Thorsten Ball", "url": "https://registerspill.thorstenball.com/feed", "priority": 75, "hint": "tips", "filter": True, "long": True},
    {"name": "Hamel Husain", "url": "https://hamel.dev/index.xml", "priority": 75, "hint": "tips", "long": True},
    {"name": "Eugene Yan", "url": "https://eugeneyan.com/rss/", "priority": 65, "hint": "tips", "filter": True, "long": True},
    {"name": "Addy Osmani", "url": "https://addyo.substack.com/feed", "priority": 75, "hint": "tips", "filter": True, "long": True, "fallbacks": ["https://addyosmani.com/rss.xml", "https://news.google.com/rss/search?q=site:addyo.substack.com&hl=en&gl=US&ceid=US:en"]},
    {"name": "Martin Fowler", "url": "https://martinfowler.com/feed.atom", "priority": 75, "filter": True, "long": True},
    {"name": "Kent Beck", "url": "https://tidyfirst.substack.com/feed", "priority": 65, "filter": True, "long": True, "fallbacks": ["https://news.google.com/rss/search?q=site:tidyfirst.substack.com&hl=en&gl=US&ceid=US:en"]},
    {"name": "Vicki Boykis", "url": "https://vickiboykis.com/index.xml", "priority": 60, "filter": True, "long": True},
    {"name": "Andrej Karpathy", "url": "https://karpathy.bearblog.dev/feed/", "priority": 90, "long": True},
    {"name": "Sebastian Raschka", "url": "https://magazine.sebastianraschka.com/feed", "priority": 85, "long": True},
    {"name": "The Pragmatic Engineer", "url": "https://blog.pragmaticengineer.com/rss/", "priority": 70, "filter": True, "long": True},
    {"name": "swyx", "url": "https://www.swyx.io/rss.xml", "priority": 70, "filter": True, "long": True},
    {"name": "One Useful Thing (Ethan Mollick)", "url": "https://www.oneusefulthing.org/feed", "priority": 80, "hint": "tips", "long": True},

    # ============ NEWSLETTERE & ANALIZĂ ============
    {"name": "Latent Space", "url": "https://www.latent.space/feed", "priority": 80, "long": True},
    {"name": "Interconnects (Nathan Lambert)", "url": "https://www.interconnects.ai/feed", "priority": 80, "long": True},
    {"name": "Import AI", "url": "https://importai.substack.com/feed", "priority": 75, "long": True, "fallbacks": ["https://jack-clark.net/feed/", "https://news.google.com/rss/search?q=site:importai.substack.com&hl=en&gl=US&ceid=US:en"]},
    {"name": "Zvi Mowshowitz", "url": "https://thezvi.substack.com/feed", "priority": 70, "long": True, "fallbacks": ["https://thezvi.wordpress.com/feed/", "https://news.google.com/rss/search?q=site:thezvi.substack.com&hl=en&gl=US&ceid=US:en"]},
    {"name": "Understanding AI", "url": "https://www.understandingai.org/feed", "priority": 75, "long": True},
    {"name": "Exponential View", "url": "https://www.exponentialview.co/feed", "priority": 65, "filter": True, "long": True},
    {"name": "AI Snake Oil", "url": "https://www.aisnakeoil.com/feed", "priority": 70, "long": True},
    {"name": "Gary Marcus", "url": "https://garymarcus.substack.com/feed", "priority": 55, "long": True, "fallbacks": ["https://news.google.com/rss/search?q=site:garymarcus.substack.com&hl=en&gl=US&ceid=US:en"]},
    {"name": "Dwarkesh Podcast", "url": "https://www.dwarkesh.com/feed", "priority": 70, "long": True},
    {"name": "TLDR AI", "url": "https://tldr.tech/api/rss/ai", "priority": 70},
    {"name": "Last Week in AI", "url": "https://lastweekin.ai/feed", "priority": 65, "long": True},
    {"name": "Ben's Bites", "url": "https://www.bensbites.com/feed", "priority": 65},
    {"name": "LessWrong (curated)", "url": "https://www.lesswrong.com/feed.xml?view=curated-rss", "priority": 55, "long": True},

    # ============ LABORATOARE & CERCETARE ============
    {"name": "OpenAI", "url": "https://openai.com/news/rss.xml", "priority": 88},
    {"name": "Google AI Blog", "url": "https://blog.google/technology/ai/rss/", "priority": 80},
    {"name": "Google Research", "url": "https://research.google/blog/rss/", "priority": 78},
    {"name": "Google Developers", "url": "https://developers.googleblog.com/feeds/posts/default", "priority": 65, "filter": True},
    {"name": "Microsoft Research", "url": "https://www.microsoft.com/en-us/research/feed/", "priority": 70, "long": True},
    {"name": "Apple Machine Learning Research", "url": "https://machinelearning.apple.com/rss.xml", "priority": 65, "long": True},
    {"name": "Meta Engineering", "url": "https://engineering.fb.com/feed/", "priority": 60, "filter": True, "long": True},
    {"name": "Allen Institute for AI", "url": "https://allenai.org/rss.xml", "priority": 65, "long": True},
    {"name": "BAIR (Berkeley)", "url": "https://bair.berkeley.edu/blog/feed.xml", "priority": 60, "long": True},
    {"name": "Hugging Face", "url": "https://huggingface.co/blog/feed.xml", "priority": 82, "hint": "tools"},
    {"name": "Mistral AI", "url": "https://mistral.ai/rss.xml", "priority": 70, "long": True},
    {"name": "Nature - Machine Learning", "url": "https://www.nature.com/subjects/machine-learning.rss", "priority": 60, "long": True, "fallbacks": ["https://www.nature.com/natmachintell.rss", "https://news.google.com/rss/search?q=site:nature.com/subjects/machine-learning&hl=en&gl=US&ceid=US:en"]},

    # ============ PLATFORME & INFRASTRUCTURĂ ============
    {"name": "AWS Machine Learning Blog", "url": "https://aws.amazon.com/blogs/machine-learning/feed/", "priority": 65},
    {"name": "Databricks", "url": "https://www.databricks.com/feed", "priority": 55, "filter": True},
    {"name": "NVIDIA Developer", "url": "https://developer.nvidia.com/blog/feed/", "priority": 55, "filter": True},
    {"name": "Together AI", "url": "https://www.together.ai/blog/rss.xml", "priority": 60, "hint": "tools", "long": True},
    {"name": "Replicate", "url": "https://replicate.com/blog/rss", "priority": 55, "hint": "tools", "long": True},
    {"name": "Weights & Biases", "url": "https://wandb.ai/fully-connected/rss.xml", "priority": 55, "hint": "tools", "long": True},
    {"name": "Pinecone", "url": "https://www.pinecone.io/blog/rss.xml", "priority": 50, "hint": "tools", "filter": True, "long": True},
    {"name": "Cloudflare - AI", "url": "https://blog.cloudflare.com/tag/ai/rss/", "priority": 65, "hint": "tools"},
    {"name": "Vercel", "url": "https://vercel.com/atom", "priority": 60, "hint": "tools", "filter": True},
    {"name": "Docker", "url": "https://www.docker.com/blog/feed/", "priority": 55, "hint": "tools", "filter": True, "long": True},

    # ============ UNELTE PENTRU DEZVOLTATORI (IDE, agenți de cod, framework-uri) ============
    {"name": "Cursor - Changelog", "url": "https://cursor.com/changelog/rss.xml", "priority": 75, "hint": "tools", "long": True},
    {"name": "GitHub Blog - AI & ML", "url": "https://github.blog/ai-and-ml/feed/", "priority": 75, "hint": "tools", "long": True},
    {"name": "GitHub Changelog", "url": "https://github.blog/changelog/feed/", "priority": 60, "hint": "tools", "filter": True},
    {"name": "JetBrains - AI", "url": "https://blog.jetbrains.com/ai/feed/", "priority": 65, "hint": "tools", "long": True},
    {"name": "Zed", "url": "https://zed.dev/blog.rss", "priority": 65, "hint": "tools", "filter": True, "long": True},
    {"name": "Sourcegraph", "url": "https://sourcegraph.com/blog/rss.xml", "priority": 60, "hint": "tools", "filter": True, "long": True},
    {"name": "Replit", "url": "https://blog.replit.com/feed.xml", "priority": 55, "hint": "tools", "filter": True, "long": True},
    {"name": "Ollama", "url": "https://ollama.com/blog/rss.xml", "priority": 65, "hint": "tools", "long": True},
    rel("OpenAI Codex CLI", "openai/codex", 80),
    rel("Gemini CLI", "google-gemini/gemini-cli", 75),
    rel("OpenAI Agents SDK", "openai/openai-agents-python", 65),
    rel("OpenAI Python SDK", "openai/openai-python", 55),
    rel("LangChain", "langchain-ai/langchain", 55),
    rel("LangGraph", "langchain-ai/langgraph", 55),
    rel("Cline", "cline/cline", 60),
    rel("Ollama", "ollama/ollama", 60),
    rel("llama.cpp", "ggml-org/llama.cpp", 55),
    rel("vLLM", "vllm-project/vllm", 50),
    rel("Transformers", "huggingface/transformers", 55),

    # ============ GEMINI / GOOGLE (API, AI Studio, DeepMind) ============
    {"name": "Google DeepMind Blog", "url": "https://deepmind.google/blog/rss.xml", "priority": 85, "long": True},
    {"name": "Google - Gemini (blog)", "url": "https://blog.google/products/gemini/rss/", "priority": 82},
    {"name": "Google - AI Studio & dezvoltatori", "url": "https://blog.google/innovation-and-ai/technology/developers-tools/rss/", "priority": 72, "hint": "tools"},
    rel("Gemini API Python SDK (python-genai)", "googleapis/python-genai", 70),
    rel("Gemini API JS SDK (js-genai)", "googleapis/js-genai", 65),
    rel("Google ADK Python", "google/adk-python", 60),
    {"name": "Gemini / AI Studio / Vertex - presă (Google News)", "url": "https://news.google.com/rss/search?q=Gemini+OR+%22Google+AI+Studio%22+OR+%22Vertex+AI%22&hl=en&gl=US&ceid=US:en", "priority": 40, "gnews": True, "cap": 6},

    # ============ PRESĂ MONDIALĂ, SINTEZĂ, REGLEMENTARE ============
    {"name": "Techmeme", "url": "https://www.techmeme.com/feed.xml", "priority": 70, "filter": True},
    {"name": "Guardian - AI", "url": "https://www.theguardian.com/technology/artificialintelligenceai/rss", "priority": 62},
    {"name": "Financial Times - AI", "url": "https://www.ft.com/artificial-intelligence?format=rss", "priority": 62},
    {"name": "SCMP - Tech (China)", "url": "https://www.scmp.com/rss/36/feed", "priority": 50, "filter": True},
    {"name": "Epoch AI", "url": "https://epoch.ai/atom.xml", "priority": 60, "long": True},
    {"name": "Platformer", "url": "https://www.platformer.news/rss/", "priority": 55, "filter": True, "long": True},
    {"name": "Politico Europe - Tech", "url": "https://www.politico.eu/section/technology/feed/", "priority": 55, "filter": True},
    {"name": "EU AI Act Newsletter", "url": "https://artificialintelligenceact.substack.com/feed", "priority": 65, "long": True, "fallbacks": ["https://artificialintelligenceact.eu/feed/", "https://news.google.com/rss/search?q=site:artificialintelligenceact.substack.com&hl=en&gl=US&ceid=US:en"]},
    {"name": "Comisia Europeană - strategie digitală", "url": "https://digital-strategy.ec.europa.eu/en/rss.xml", "priority": 65, "filter": True, "long": True},

    # ============ ROMÂNIA (filtrate pe termeni AI în română) ============
    {"name": "Digi24 - Sci-Tech", "url": "https://www.digi24.ro/rss/stiri/sci-tech", "priority": 55, "filter": "ai_ro"},
    {"name": "Start-up.ro", "url": "https://start-up.ro/feed/", "priority": 55, "filter": "ai_ro"},
    {"name": "HotNews", "url": "https://www.hotnews.ro/rss", "priority": 50, "filter": "ai_ro"},
    {"name": "G4Media", "url": "https://www.g4media.ro/feed", "priority": 50, "filter": "ai_ro"},
    {"name": "Mediafax", "url": "https://www.mediafax.ro/rss/", "priority": 45, "filter": "ai_ro"},
    {"name": "Gadget.ro", "url": "https://www.gadget.ro/feed/", "priority": 45, "filter": "ai_ro"},
    {"name": "Inteligență artificială în România (Google News)", "url": "https://news.google.com/rss/search?q=inteligen%C8%9B%C4%83+artificial%C4%83&hl=ro&gl=RO&ceid=RO:ro", "priority": 40, "gnews": True, "cap": 8, "filter": "ai_ro"},

    # ============ PRESĂ TECH & COMUNITATE ============
    {"name": "TechCrunch - AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "priority": 65},
    {"name": "The Verge - AI", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "priority": 60},
    {"name": "Ars Technica - AI", "url": "https://arstechnica.com/ai/feed/", "priority": 68},
    {"name": "WIRED - AI", "url": "https://www.wired.com/feed/tag/ai/latest/rss", "priority": 62},
    {"name": "MIT Technology Review - AI", "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed", "priority": 62, "long": True},
    {"name": "IEEE Spectrum - AI", "url": "https://spectrum.ieee.org/feeds/topic/artificial-intelligence.rss", "priority": 60, "long": True},
    {"name": "ZDNET - AI", "url": "https://www.zdnet.com/topic/artificial-intelligence/rss.xml", "priority": 55},
    {"name": "The Decoder", "url": "https://the-decoder.com/feed/", "priority": 65},
    {"name": "MarkTechPost", "url": "https://www.marktechpost.com/feed/", "priority": 50},
    {"name": "KDnuggets", "url": "https://www.kdnuggets.com/feed", "priority": 45, "long": True},
    {"name": "Towards Data Science", "url": "https://towardsdatascience.com/feed", "priority": 45, "filter": True, "long": True},
    {"name": "Hacker News (prima pagină)", "url": "https://news.ycombinator.com/rss", "priority": 70, "filter": True},
    {"name": "Lobsters - AI", "url": "https://lobste.rs/t/ai.rss", "priority": 60},
    {"name": "DEV - AI", "url": "https://dev.to/feed/tag/ai", "priority": 45},
    {"name": "DEV - LLM", "url": "https://dev.to/feed/tag/llm", "priority": 45},
]
