#!/usr/bin/env python3
"""
Telegram Reporter v2.1 — Rapport complet avec API Key Manager.
"""
import os
import json
from datetime import datetime, timedelta
from pathlib import Path

# Import sqlite3 avec fallback
try:
    import sqlite3
    SQLITE_AVAILABLE = True
except ImportError:
    SQLITE_AVAILABLE = False

# Import API Key Manager
try:
    from skills.api_keys.api_key_manager import format_api_keys_status_for_telegram
    API_KEY_MANAGER_AVAILABLE = True
except ImportError:
    API_KEY_MANAGER_AVAILABLE = False

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
SITE_URL = os.getenv("SITE_URL", "https://example.com").rstrip("/")
SITE_NAME = os.getenv("SITE_NAME", "Tech Reviews Hub")
CONTENT_NICHE = os.getenv("CONTENT_NICHE", "ai-tools")

# Chemins
DB_PATH = Path(__file__).parent.parent.parent / "data" / "db" / "agent.db"
PUBLIC_DIR = Path(__file__).parent.parent.parent / "public"


def _send_telegram(message: str) -> bool:
    """Envoie un message Telegram. Retourne True si succès."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[TELEGRAM] ⚠️ Credentials manquants")
        print(message)
        return False
    try:
        import requests
        resp = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            },
            timeout=15
        )
        if resp.status_code == 200:
            return True
        else:
            print(f"[TELEGRAM] Error {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        print(f"[TELEGRAM] Erreur envoi: {e}")
        return False


def _get_db_stats() -> dict:
    """Récupère les statistiques depuis la DB."""
    stats = {
        "articles_total": 0,
        "articles_published": 0,
        "articles_draft": 0,
        "keywords_total": 0,
        "keywords_by_source": {},
        "recent_articles": [],
        "internal_links_count": 0,
        "logs_total": 0,
        "last_run": "N/A",
        "errors_last_24h": 0,
        # SEO 2026: Topical clusters
        "clusters_total": 0,
        "clusters_coverage": {},  # {cluster_name: covered/total}
        "cluster_names": [],
        # Multi-sites
        "sites_total": 0,
        "sites_active": 0,
        "sites_list": [],  # Liste des sites avec stats
        "total_articles_all_sites": 0,
    }

    if not SQLITE_AVAILABLE or not DB_PATH.exists():
        return stats

    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        # Articles
        try:
            c.execute("SELECT COUNT(*) as n FROM articles")
            stats["articles_total"] = c.fetchone()["n"]
            c.execute("SELECT COUNT(*) as n FROM articles WHERE status='published'")
            stats["articles_published"] = c.fetchone()["n"]
            c.execute("SELECT COUNT(*) as n FROM articles WHERE status='draft'")
            stats["articles_draft"] = c.fetchone()["n"]
        except Exception:
            pass

        # Derniers articles publiés
        try:
            c.execute("""
                SELECT title, slug, canonical_url, created_at, status
                FROM articles
                ORDER BY created_at DESC
                LIMIT 5
            """)
            stats["recent_articles"] = [dict(row) for row in c.fetchall()]
        except Exception:
            pass

        # Keywords
        try:
            c.execute("SELECT COUNT(*) as n FROM keywords")
            stats["keywords_total"] = c.fetchone()["n"]
        except Exception:
            pass

        # Sources keywords
        try:
            c.execute("SELECT source, COUNT(*) as n FROM keywords GROUP BY source")
            for row in c.fetchall():
                stats["keywords_by_source"][row["source"] or "unknown"] = row["n"]
        except Exception:
            pass

        # Internal links
        try:
            c.execute("SELECT COUNT(*) as n FROM internal_links")
            stats["internal_links_count"] = c.fetchone()["n"]
        except Exception:
            pass

        # Logs
        try:
            c.execute("SELECT COUNT(*) as n FROM logs")
            stats["logs_total"] = c.fetchone()["n"]
            c.execute("SELECT created_at FROM logs ORDER BY created_at DESC LIMIT 1")
            row = c.fetchone()
            if row:
                stats["last_run"] = str(row["created_at"])[:19]
        except Exception:
            pass

        # Erreurs 24h
        try:
            since = (datetime.now() - timedelta(hours=24)).isoformat()
            c.execute(
                "SELECT COUNT(*) as n FROM logs WHERE level='ERROR' AND created_at > ?",
                (since,)
            )
            stats["errors_last_24h"] = c.fetchone()["n"]
        except Exception:
            pass

        # SEO 2026: Topical clusters
        try:
            # Vérifier si la table existe
            c.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name='topic_clusters'
            """)
            if c.fetchone():
                # Clusters totaux
                c.execute("SELECT COUNT(*) as n FROM topic_clusters WHERE niche = ?", (CONTENT_NICHE,))
                stats["clusters_total"] = c.fetchone()["n"]

                # Couverture des clusters avec détails pour barre de progression
                c.execute("""
                    SELECT tc.id, tc.cluster_name, tc.target_articles,
                           COUNT(CASE WHEN ca.status='covered' THEN 1 END) as covered
                    FROM topic_clusters tc
                    LEFT JOIN cluster_articles ca ON tc.id = ca.cluster_id
                    WHERE tc.niche = ?
                    GROUP BY tc.id
                    ORDER BY covered DESC
                """, (CONTENT_NICHE,))

                for row in c.fetchall():
                    cluster_name = row["cluster_name"]
                    covered = row["covered"] or 0
                    total = row["target_articles"] or 15
                    pct = int((covered / total * 100)) if total > 0 else 0
                    stats["cluster_names"].append(cluster_name)
                    stats["clusters_coverage"][cluster_name] = {
                        "covered": covered,
                        "total": total,
                        "pct": pct
                    }

        except Exception as e:
            print(f"[TELEGRAM] Clusters error: {e}")

        # Multi-sites: récupérer les sites et leurs stats
        try:
            c.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name='sites'
            """)
            if c.fetchone():
                # Sites totaux et actifs
                c.execute("SELECT COUNT(*) as n FROM sites")
                stats["sites_total"] = c.fetchone()["n"]
                c.execute("SELECT COUNT(*) as n FROM sites WHERE status='active'")
                stats["sites_active"] = c.fetchone()["n"]

                # Liste des sites avec stats articles (published/draft)
                c.execute("""
                    SELECT s.site_slug, s.site_name, s.niche, s.site_url, s.status,
                           COUNT(CASE WHEN a.status='published' THEN 1 END) as published,
                           COUNT(CASE WHEN a.status='draft' THEN 1 END) as draft
                    FROM sites s
                    LEFT JOIN articles a ON s.site_slug = ? OR 1=1  -- Cross-site count
                    GROUP BY s.site_slug
                    ORDER BY published DESC
                """, (CONTENT_NICHE,))

                for row in c.fetchall():
                    published = row["published"] or 0
                    draft = row["draft"] or 0
                    stats["sites_list"].append({
                        "slug": row["site_slug"],
                        "name": row["site_name"],
                        "niche": row["niche"],
                        "url": row["site_url"],
                        "published": published,
                        "draft": draft,
                        "status": row["status"]
                    })
                    stats["total_articles_all_sites"] += published + draft

        except Exception as e:
            print(f"[TELEGRAM] Multi-sites error: {e}")

        conn.close()
    except Exception as e:
        print(f"[TELEGRAM] DB error: {e}")

    return stats


def _estimate_revenue(published_count: int) -> dict:
    """
    Estimation conservative du revenu potentiel.
    Basé sur: 1 article = ~$15-50/mois en moyenne dans la niche AI tools.
    """
    low = published_count * 8
    mid = published_count * 25
    high = published_count * 60
    return {"low": low, "mid": mid, "high": high}


def _get_api_keys_status() -> str:
    """Vérifie les clés API configurées via API Key Manager."""
    if API_KEY_MANAGER_AVAILABLE:
        return format_api_keys_status_for_telegram()
    else:
        # Fallback ancienne méthode
        keys_status = []
        checks = [
            ("SERPAPI_KEY", "SerpAPI"),
            ("VALUESERP_API_KEY", "ValueSERP"),
            ("TELEGRAM_BOT_TOKEN", "Telegram"),
        ]
        for env_key, display in checks:
            val = os.getenv(env_key, "")
            if val and val not in ["your_token", "your_chat_id", "bot_token_ici", "chat_id_ici"]:
                keys_status.append(f"✅ {display}")
            else:
                keys_status.append(f"❌ {display}")
        return "\n".join(f"  {s}" for s in keys_status)


def _get_sitemap_status() -> str:
    """Vérifie l'existence du sitemap."""
    sitemap_path = PUBLIC_DIR / "sitemap.xml"
    if sitemap_path.exists():
        size = os.path.getsize(sitemap_path)
        mtime = datetime.fromtimestamp(os.path.getmtime(sitemap_path))
        return f"✅ {SITE_URL}/sitemap.xml\n  └─ Mis à jour: {mtime.strftime('%d/%m %H:%M')} | {size} bytes"
    return "❌ Non généré"


def _get_site_health() -> str:
    """Vérifie les fichiers du site."""
    checks = {
        "index.html": PUBLIC_DIR / "index.html",
        "sitemap.xml": PUBLIC_DIR / "sitemap.xml",
        "robots.txt": PUBLIC_DIR / "robots.txt",
        "feed.xml": PUBLIC_DIR / "feed.xml",
    }

    status = []
    for name, path in checks.items():
        if path.exists():
            status.append(f"✅ {name}")
        else:
            status.append(f"❌ {name}")

    return "\n".join(f"  {s}" for s in status)


def format_report(hours: int = 4) -> str:
    """Formate le rapport complet pour Telegram."""
    stats = _get_db_stats()
    revenue = _estimate_revenue(stats["articles_published"])

    lines = [
        "📊 <b>HERMES SEO AGENT v3.0 — MULTI-SITES</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🕐 Période: {hours}h | {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "🌐 <b>MULTI-SITES</b>",
        f"  Sites: {stats['sites_active']}/{stats['sites_total']} actifs",
        f"  Articles total (tous sites): {stats['total_articles_all_sites']}",
    ]

    # Tableau sites avec Published/Draft
    if stats["sites_list"]:
        lines.extend([
            "",
            "  📊 Sites:",
            "  <pre>",
            f"  {'Site':<18} | {'Niche':<12} | {'Pub':>4} | {'Draft':>4}",
            "  " + "-" * 50,
        ])
        for site in stats["sites_list"][:5]:
            status_icon = "✅" if site["status"] == "active" else "💤"
            slug = f"{status_icon} {site['slug'][:15]}"
            niche = site['niche'][:11]
            published = site.get('published', site.get('articles', 0))
            draft = site.get('draft', 0)
            lines.append(f"  {slug:<18} | {niche:<12} | {published:>4} | {draft:>4}")
        lines.append("  </pre>")

    lines.extend([
        "",
        "📝 <b>CONTENU</b>",
        f"  Articles (site actuel): {stats['articles_total']} total",
        f"  └─ Publiés: {stats['articles_published']} | Brouillons: {stats['articles_draft']}",
        f"  Mots-clés: {stats['keywords_total']}",
    ])

    # SEO 2026: Sources keywords
    if stats["keywords_by_source"]:
        lines.append("  📊 Sources mots-clés:")
        for source, count in sorted(stats["keywords_by_source"].items(), key=lambda x: -x[1]):
            lines.append(f"    • {source}: {count}")

    if stats["internal_links_count"] > 0:
        lines.append(f"  🔗 Liens internes: {stats['internal_links_count']}")

    # SEO 2026: Topical clusters avec barres de progression
    if stats["clusters_total"] > 0:
        lines.extend([
            "",
            "🎯 <b>TOPICAL CLUSTERS</b>",
            f"  Clusters planifiés: {stats['clusters_total']}",
        ])

        for cluster_name in stats["cluster_names"][:5]:
            coverage = stats["clusters_coverage"].get(cluster_name, {})
            if isinstance(coverage, dict):
                covered = coverage.get("covered", 0)
                total = coverage.get("total", 15)
                pct = coverage.get("pct", 0)
                # Barre de progression
                bars = int(pct / 10)
                bar = "█" * bars + "░" * (10 - bars)
                lines.append(f"  {cluster_name:<25} {bar} {pct:>3}% ({covered}/{total})")
            else:
                # Fallback ancien format
                lines.append(f"  • {cluster_name}: {coverage}")

    # Affiliation status
    try:
        import sys
        affiliate_path = str(Path(__file__).parent.parent.parent)
        if affiliate_path not in sys.path:
            sys.path.insert(0, affiliate_path)
        from skills.affiliate_manager.affiliate_manager import list_missing_affiliates
        affiliate_status = list_missing_affiliates()
        lines.extend([
            "",
            "💼 <b>AFFILIATION</b>",
            f"  Programmes: {affiliate_status['total_products']} total",
            f"  ✅ Actifs: {affiliate_status['active']}",
            f"  ⚠️ Placeholders: {affiliate_status['placeholders']}",
        ])
        if affiliate_status['placeholders'] > 0:
            lines.append("  ℹ️ Configure tes liens dans data/affiliate_links.json")
    except Exception as e:
        # Section facultative - logger l'erreur sans crasher
        import os
        if os.getenv('DEBUG'):
            print(f"[TELEGRAM] Affiliation section error: {e}")

    # Estimation revenu
    if stats["articles_published"] > 0:
        lines.extend([
            "",
            "💰 <b>ESTIMATION REVENUS</b>",
            f"  Bas: ${revenue['low']}/mois | Médian: ${revenue['mid']}/mois | Haut: ${revenue['high']}/mois",
        ])

    # Derniers articles
    if stats["recent_articles"]:
        lines.extend([
            "",
            "📰 <b>DERNIERS ARTICLES</b>",
        ])
        for article in stats["recent_articles"][:3]:
            status_icon = "✅" if article["status"] == "published" else "📝"
            title = article["title"][:40] + "..." if len(article["title"]) > 40 else article["title"]
            lines.append(f"  {status_icon} {title}")

    # SEO santé
    lines.extend([
        "",
        "🔍 <b>SEO TECHNIQUE</b>",
        _get_sitemap_status(),
        _get_site_health(),
    ])

    # API Keys
    lines.extend([
        "",
        "🔑 <b>API KEYS</b>",
        _get_api_keys_status(),
    ])

    # SEO 2026: Prochaine action
    lines.extend([
        "",
        "🎯 <b>PROCHAINE ACTION</b>",
    ])
    if stats["articles_published"] < 20:
        lines.append("  ⚡ Priorité: Densifier les clusters")
        lines.append(f"     Objectif: 50+ articles | Actuel: {stats['articles_published']}")
    elif stats["keywords_total"] < 100:
        lines.append("  ⚡ Priorité: Lancer recherche mots-clés")
        lines.append(f"     Objectif: 200+ keywords | Actuel: {stats['keywords_total']}")
    else:
        lines.append("  ✅ Mode maintenance: Monitorer et optimiser")

    # Erreurs
    if stats["errors_last_24h"] > 0:
        lines.extend([
            "",
            f"⚠️ <b>ERREURS 24H</b>: {stats['errors_last_24h']}",
        ])

    lines.extend([
        "",
        "━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🤖 Portefeuille: {stats['sites_total']} sites",
        f"📍 Site actuel: {SITE_NAME} ({CONTENT_NICHE})",
    ])

    return "\n".join(lines)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Send Telegram report")
    parser.add_argument("--hours", type=int, default=4,
                       help="Period to report (default: 4)")
    parser.add_argument("--dry-run", action="store_true",
                       help="Format report but don't send")

    args = parser.parse_args()

    report = format_report(args.hours)

    if args.dry_run:
        print(report)
        return {"status": "dry_run", "report": report}

    print("Sending Telegram report...")
    result = _send_telegram(report)

    if result:
        print("✓ Report sent successfully")
        return {"status": "success"}
    else:
        print("✗ Failed to send")
        return {"status": "error"}


if __name__ == "__main__":
    main()
