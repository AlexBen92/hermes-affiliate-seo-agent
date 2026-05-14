#!/usr/bin/env python3
"""
SEO Keyword Research Skill v2.0 - Multi-Source
Discovers keywords in a niche with volume and difficulty estimates.
Sources: Google, Bing, DuckDuckGo, YouTube, Amazon Autosuggest + SerpAPI/ValueSERP (optional)
"""
import os
import sys
import json
import random
import re
import time
import argparse
import requests
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

load_dotenv()

# Import DB functions avec fallback
try:
    from scripts.db_insert import insert_keyword
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    insert_keyword = None

# User-Agent pour éviter les blocs
_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"

# Seed keywords by niche
NICHE_SEEDS = {
    "ai-tools": [
        "ai writing tools", "chatgpt alternatives", "ai content generator",
        "best ai software", "ai for content marketing", "automated writing",
        "ai copywriting", "artificial intelligence tools", "machine learning tools"
    ],
    "crypto": [
        "best crypto exchanges", "bitcoin wallet", "defi platforms",
        "crypto trading tools", "ethereum staking", "crypto portfolio tracker",
        "nft marketplace", "web3 tools", "crypto analytics"
    ],
    "saas": [
        "project management software", "team collaboration tools",
        "crm software", "email marketing tools", "automation software",
        "saas analytics", "productivity tools", "remote work software"
    ]
}

# Modifiers to generate long-tail variations
MODIFIERS = [
    "best", "top", "comparison", "vs", "alternatives", "review",
    "guide", "tutorial", "how to", "for beginners", "free", "open source",
    "2025", "2026", "pricing", "demo", "trial"
]


# ─────────────────────────────────────────────────────────────
# SOURCES GRATUITES — 0 clé API requise
# ─────────────────────────────────────────────────────────────

def _fetch_google_suggest(keyword: str, lang: str = "en", region: str = "us") -> list[str]:
    """Google Autosuggest — illimité, 0 auth."""
    try:
        resp = requests.get(
            "https://suggestqueries.google.com/complete/search",
            params={"client": "firefox", "q": keyword, "hl": lang, "gl": region},
            headers={"User-Agent": _UA},
            timeout=8
        )
        if resp.status_code == 200:
            data = resp.json()
            return data[1] if len(data) > 1 else []
    except Exception:
        pass
    return []


def _fetch_bing_suggest(keyword: str, lang: str = "en-US") -> list[str]:
    """Bing Autosuggest — API publique, illimitée, 0 auth."""
    try:
        resp = requests.get(
            "https://api.bing.com/osjson.aspx",
            params={"query": keyword, "language": lang, "form": "OSDJAS"},
            headers={"User-Agent": _UA},
            timeout=8
        )
        if resp.status_code == 200:
            data = resp.json()
            return data[1] if len(data) > 1 else []
    except Exception:
        pass
    return []


def _fetch_duckduckgo_suggest(keyword: str) -> list[str]:
    """DuckDuckGo Autosuggest — illimité, 0 auth, résultats différents."""
    try:
        resp = requests.get(
            "https://duckduckgo.com/ac/",
            params={"q": keyword, "type": "list"},
            headers={"User-Agent": _UA},
            timeout=8
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
                return data[1]
            elif isinstance(data, list):
                return [item.get("phrase", "") for item in data if isinstance(item, dict)]
    except Exception:
        pass
    return []


def _fetch_youtube_suggest(keyword: str) -> list[str]:
    """YouTube Autosuggest — contenu long-tail unique, 0 auth."""
    try:
        resp = requests.get(
            "https://suggestqueries.google.com/complete/search",
            params={"client": "youtube", "ds": "yt", "q": keyword},
            headers={"User-Agent": _UA},
            timeout=8
        )
        if resp.status_code == 200:
            text = resp.text
            match = re.search(r'\$(.+)\$', text)
            if match:
                items = re.findall(r'"([^"]+)"', match.group(0))
                return items
    except Exception:
        pass
    return []


def _fetch_amazon_suggest(keyword: str) -> list[str]:
    """Amazon Autosuggest — intent commercial fort, 0 auth."""
    try:
        resp = requests.get(
            "https://completion.amazon.com/api/2017/suggestions",
            params={
                "mid": "ATVPDKIKX0DER",
                "alias": "aps",
                "prefix": keyword,
                "limit": "10"
            },
            headers={"User-Agent": _UA},
            timeout=8
        )
        if resp.status_code == 200:
            data = resp.json()
            suggestions = data.get("suggestions", [])
            return [s.get("value", "") for s in suggestions]
    except Exception:
        pass
    return []


def _alphabet_expansion(keyword: str, source_fn) -> list[str]:
    """Expand keyword avec l'alphabet pour maximiser les suggestions."""
    all_suggestions = []

    # Questions
    for prefix in ["how to", "what is", "best", "top", "vs", "review", "alternative"]:
        query = f"{prefix} {keyword}"
        results = source_fn(query)
        all_suggestions.extend(results)
        time.sleep(0.2)

    # Alphabet A-F (éviter le rate limit)
    for char in "abcdef":
        query = f"{keyword} {char}"
        results = source_fn(query)
        all_suggestions.extend(results)
        time.sleep(0.2)

    return all_suggestions


# ─────────────────────────────────────────────────────────────
# SOURCES PAYANTES OPTIONNELLES (si clé dispo dans .env)
# ─────────────────────────────────────────────────────────────

def _fetch_serpapi(keyword: str) -> list[dict]:
    """SerpAPI — 100 req/mois free."""
    api_key = os.getenv("SERPAPI_KEY", "")
    if not api_key:
        return []
    try:
        resp = requests.get(
            "https://serpapi.com/search",
            params={
                "q": keyword,
                "api_key": api_key,
                "engine": "google",
                "num": "10",
                "gl": "us",
                "hl": "en"
            },
            timeout=15
        )
        if resp.status_code == 200:
            data = resp.json()
            results = []
            for item in data.get("related_searches", []):
                results.append({
                    "keyword": item.get("query", ""),
                    "volume": 800,
                    "difficulty": 40,
                    "cpc": 2.5,
                    "source": "serpapi"
                })
            for item in data.get("related_questions", []):
                results.append({
                    "keyword": item.get("question", ""),
                    "volume": 600,
                    "difficulty": 35,
                    "cpc": 2.0,
                    "source": "serpapi_paa"
                })
            return results
    except Exception as e:
        print(f"[SEO] SerpAPI error: {e}")
    return []


def _fetch_valueserp(keyword: str) -> list[dict]:
    """ValueSERP — 100 req/mois free."""
    api_key = os.getenv("VALUESERP_API_KEY", "")
    if not api_key:
        return []
    try:
        resp = requests.get(
            "https://api.valueserp.com/search",
            params={
                "api_key": api_key,
                "q": keyword,
                "num": "10",
                "include_related_searches": "true"
            },
            timeout=15
        )
        if resp.status_code == 200:
            data = resp.json()
            results = []
            for item in data.get("related_searches", []):
                results.append({
                    "keyword": item.get("query", ""),
                    "volume": 700,
                    "difficulty": 38,
                    "cpc": 2.2,
                    "source": "valueserp"
                })
            return results
    except Exception as e:
        print(f"[SEO] ValueSERP error: {e}")
    return []


# ─────────────────────────────────────────────────────────────
# FONCTION PRINCIPALE MULTI-SOURCE
# ─────────────────────────────────────────────────────────────

def research_keywords_multisource(
    niche: str,
    seed_keywords: list[str] = None,
    max_results: int = 50
) -> list[dict]:
    """
    Recherche de mots-clés multi-source avec PRIORITÉ SERPAPI.
    Sources actives (par ordre de priorité):
    1. SerpAPI (si SERPAPI_KEY dans .env) — PRIORITÉ 🔥
    2. ValueSERP (si VALUESERP_API_KEY dans .env)
    3. Google Autosuggest (illimité, 0 auth)
    4. Bing Autosuggest (illimité, 0 auth)
    5. DuckDuckGo Autosuggest (illimité, 0 auth)
    6. YouTube Autosuggest (0 auth, intent informatif)
    7. Amazon Autosuggest (0 auth, intent commercial)
    """
    if seed_keywords is None:
        seed_keywords = [niche.replace("-", " "), f"best {niche.replace('-', ' ')}"]

    all_raw: list[str] = []
    structured: list[dict] = []

    print(f"[SEO] 🔍 Recherche multi-source pour: {seed_keywords}")

    for seed in seed_keywords[:3]:  # Max 3 seeds pour éviter le rate limit
        # Sources payantes (si configurées) — PRIORITÉ
        structured.extend(_fetch_serpapi(seed))
        structured.extend(_fetch_valueserp(seed))

        # Google (limité pour ne pas noyer SerpAPI)
        google_results = _fetch_google_suggest(seed)
        all_raw.extend(google_results[:10])  # Limité à 10 par seed

        time.sleep(0.5)

        # Bing (limité)
        bing_results = _fetch_bing_suggest(seed)
        all_raw.extend(bing_results[:8])

        time.sleep(0.3)

        # DuckDuckGo (limité)
        ddg_results = _fetch_duckduckgo_suggest(seed)
        all_raw.extend(ddg_results[:5])

        time.sleep(0.3)

        # YouTube (limité)
        yt_results = _fetch_youtube_suggest(seed)
        all_raw.extend([r for r in yt_results if r][:5])

        time.sleep(0.3)

        # Amazon (limité)
        amz_results = _fetch_amazon_suggest(seed)
        all_raw.extend([r for r in amz_results if r][:5])

    # Convertir les raw strings en structured dicts
    niche_keyword = niche.replace("-", " ").lower()
    for kw in all_raw:
        if not kw or len(kw) < 5:
            continue

        # Estimer CPC selon la source et les mots-clés présents
        cpc = 1.2
        if any(w in kw.lower() for w in ["best", "review", "buy", "price", "cost", "top", "vs"]):
            cpc = 2.5
        if any(w in kw.lower() for w in ["tool", "software", "platform", "service", "app"]):
            cpc = 3.0
        if any(w in kw.lower() for w in ["alternative", "free", "cheap"]):
            cpc = 1.8

        structured.append({
            "keyword": kw.lower().strip(),
            "volume": 400,
            "difficulty": 30,
            "cpc": cpc,
            "source": "autosuggest"
        })

    # Dédupliquer par keyword
    seen = set()
    unique = []
    for kw in structured:
        k = kw.get("keyword", "").lower().strip()
        if k and k not in seen and len(k) > 4:
            seen.add(k)
            kw["keyword"] = k
            unique.append(kw)

    # Trier: PRIORITÉ SerpAPI/ValueSERP, puis par CPC décroissant
    unique.sort(key=lambda x: (
        0 if x.get("source", "") in ["serpapi", "serpapi_related", "serpapi_paa", "valueserp"] else 1,
        -x.get("cpc", 0)
    ))

    result = unique[:max_results]
    sources_used = list(set(r.get("source", "") for r in result))
    print(f"[SEO] ✅ {len(result)} mots-clés trouvés | Sources: {sources_used}")
    return result


# ─────────────────────────────────────────────────────────────
# FONCTIONS ORIGINALES (conservées pour compatibilité)
# ─────────────────────────────────────────────────────────────

def estimate_volume(keyword: str) -> int:
    """Estimate search volume based on keyword characteristics."""
    base_score = len(keyword.split()) * 100

    commercial_terms = ["best", "top", "review", "comparison", "pricing"]
    if any(term in keyword.lower() for term in commercial_terms):
        base_score *= 1.5

    if "2025" in keyword or "2026" in keyword:
        base_score *= 2

    return min(int(base_score * random.uniform(0.5, 3)), 50000)


def estimate_difficulty(keyword: str) -> int:
    """Estimate keyword difficulty (0-100, lower = easier)."""
    base_difficulty = 30

    word_count = len(keyword.split())
    base_difficulty -= min(word_count * 5, 20)

    if "ai" in keyword.lower():
        base_difficulty += 15
    elif "crypto" in keyword.lower():
        base_difficulty += 10

    return max(10, min(100, int(base_difficulty + random.uniform(-10, 10))))


def generate_variants(seed: str, count: int = 5) -> list:
    """Generate keyword variants from a seed."""
    variants = [seed]

    for modifier in random.sample(MODIFIERS, min(count, len(MODIFIERS))):
        if random.random() > 0.5:
            variants.append(f"{modifier} {seed}")
        else:
            variants.append(f"{seed} {modifier}")

    return variants[:count]


def discover_keywords(niche: str, count: int = 10, use_multisource: bool = True) -> dict:
    """
    Discover keywords in the specified niche.

    Args:
        niche: The niche to research (ai-tools, crypto, saas)
        count: Number of keywords to return
        use_multisource: Use multi-source autosuggest (default: True)

    Returns:
        Dict with niche and list of keywords with metrics
    """
    keywords = []
    seen = set()

    # Priorité: multi-source
    if use_multisource:
        try:
            multisource_results = research_keywords_multisource(niche, max_results=count)
            if multisource_results:
                keywords = multisource_results
                seen = set(kw["keyword"] for kw in keywords)
        except Exception as e:
            print(f"[SEO] Multi-source error: {e}, using fallback")

    # Fallback: génération classique si pas assez de résultats
    if len(keywords) < count:
        seeds = NICHE_SEEDS.get(niche, NICHE_SEEDS["ai-tools"])
        variants_needed = ((count - len(keywords)) // len(seeds)) + 1

        for seed in seeds:
            if len(keywords) >= count:
                break

            for variant in generate_variants(seed, variants_needed):
                if len(keywords) >= count:
                    break

                if variant.lower() not in seen:
                    seen.add(variant.lower())

                    keywords.append({
                        "keyword": variant.title(),
                        "search_volume": estimate_volume(variant),
                        "difficulty": estimate_difficulty(variant),
                        "cpc": round(random.uniform(0.5, 5.0), 2),
                        "source": "generated"
                    })

    # Sort by opportunity score
    for kw in keywords:
        if "opportunity" not in kw:
            kw["opportunity"] = kw.get("search_volume", 0) / max(kw.get("difficulty", 1), 1)

    keywords.sort(key=lambda x: x["opportunity"], reverse=True)

    return {
        "niche": niche,
        "generated_at": datetime.now().isoformat(),
        "keywords": keywords[:count]
    }


def save_keywords_to_db(keywords_data: dict) -> dict:
    """Save discovered keywords to the database."""
    if not DB_AVAILABLE or not insert_keyword:
        return {
            "status": "error",
            "saved": 0,
            "skipped": 0,
            "errors": 0,
            "message": "Database not available"
        }

    saved = 0
    skipped = 0
    errors = 0

    niche = keywords_data["niche"]

    for kw in keywords_data["keywords"]:
        try:
            result = insert_keyword(
                keyword=kw["keyword"],
                niche=niche,
                search_volume=kw.get("search_volume", kw.get("volume", 100)),
                difficulty=kw.get("difficulty", 30),
                cpc=kw.get("cpc", 1.0)
            )

            if result.get("status") == "success":
                saved += 1
            elif result.get("status") == "exists":
                skipped += 1
            else:
                errors += 1

        except Exception as e:
            errors += 1

    return {
        "status": "success",
        "saved": saved,
        "skipped": skipped,
        "errors": errors
    }


def main():
    parser = argparse.ArgumentParser(description="SEO Keyword Research v2.0")
    parser.add_argument("--niche", default=os.getenv("CONTENT_NICHE", "ai-tools"),
                       help="Niche to research")
    parser.add_argument("--count", type=int, default=10,
                       help="Number of keywords to generate")
    parser.add_argument("--save", action="store_true",
                       help="Save results to database")
    parser.add_argument("--output", help="Output JSON file path")
    parser.add_argument("--no-multisource", action="store_true",
                       help="Disable multi-source autosuggest")

    args = parser.parse_args()

    print(f"Researching keywords in niche: {args.niche}")

    results = discover_keywords(args.niche, args.count, use_multisource=not args.no_multisource)

    if args.save:
        save_result = save_keywords_to_db(results)
        print(f"\nSaved to DB: {save_result['saved']} new, "
              f"{save_result['skipped']} existing, "
              f"{save_result['errors']} errors")

    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Results saved to: {args.output}")

    print(f"\nTop {len(results['keywords'])} keywords:")
    for i, kw in enumerate(results["keywords"], 1):
        vol = kw.get('search_volume', kw.get('volume', 'N/A'))
        diff = kw.get('difficulty', 'N/A')
        cpc = kw.get('cpc', 'N/A')
        source = kw.get('source', 'N/A')
        print(f"  {i}. {kw['keyword']} (Vol: {vol}, Diff: {diff}, CPC: ${cpc}) [{source}]")

    return results


if __name__ == "__main__":
    main()
