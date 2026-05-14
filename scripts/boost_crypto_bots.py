#!/usr/bin/env python3
"""
Boost Crypto Bots Niche
Ajoute 10 keywords et génère des articles pour la niche crypto-bots
"""
import os
import sys
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

DB_PATH = Path(__file__).parent.parent / "data" / "db" / "agent.db"

# Keywords cibles pour crypto-bots
CRYPTO_BOTS_KEYWORDS = [
    "best crypto trading bots 2026",
    "3commas vs pionex",
    "bitget bot review",
    "automated crypto trading strategies",
    "crypto arbitrage bots",
    "grid trading bot crypto",
    "DCA bot crypto",
    "crypto bot backtesting",
    "best free crypto bot",
    "crypto futures bot",
    "crypto trading bot tutorial",
    "binance trading bot",
    "crypto scalping bot",
    "margin trading bot crypto",
    "crypto copy trading"
]


def add_crypto_keywords():
    """Ajoute les keywords crypto-bots dans la DB."""
    if not DB_PATH.exists():
        print("❌ DB not found")
        return {"added": 0}

    conn = sqlite3.connect(str(DB_PATH))
    c = conn.cursor()

    added = 0
    for keyword in CRYPTO_BOTS_KEYWORDS:
        # Vérifier si existe déjà
        c.execute("SELECT id FROM keywords WHERE keyword = ?", (keyword,))
        if not c.fetchone():
            c.execute("""
                INSERT INTO keywords (keyword, niche, search_volume, difficulty, cpc)
                VALUES (?, ?, ?, ?, ?)
            """, (keyword, "crypto-bots", 800, 45, 3.5))
            added += 1
            print(f"  + {keyword}")

    conn.commit()
    conn.close()

    return {"added": added}


def generate_crypto_articles(count: int = 5):
    """Génère des articles pour la niche crypto-bots."""
    from skills.content_writer.article_writer import generate_article_content, save_article
    from scripts.db_insert import insert_keyword

    conn = sqlite3.connect(str(DB_PATH))
    c = conn.cursor()

    # Récupérer les keywords non couverts
    c.execute("""
        SELECT keyword FROM keywords
        WHERE niche = 'crypto-bots'
        AND keyword NOT IN (SELECT keyword FROM articles WHERE keyword IS NOT NULL)
        LIMIT ?
    """, (count,))

    keywords = [row[0] for row in c.fetchall()]
    conn.close()

    if not keywords:
        print("⚠️ No new keywords to process")
        return {"generated": 0}

    print(f"📝 Generating {len(keywords)} articles...")

    generated = 0
    for keyword in keywords:
        try:
            article = generate_article_content(keyword, "crypto-bots")
            result = save_article(article)
            if result['status'] in ['success', 'partial']:
                generated += 1
                print(f"  ✅ {article['title']}")
        except Exception as e:
            print(f"  ❌ {keyword}: {e}")

    return {"generated": generated}


def main():
    print("="*50)
    print("BOOST CRYPTO-BOTS NICHE")
    print("="*50)

    # 1. Ajouter les keywords
    print("\n1️⃣ Adding keywords...")
    result = add_crypto_keywords()
    print(f"✅ {result['added']} keywords added")

    # 2. Générer les articles
    print("\n2️⃣ Generating articles...")
    result = generate_crypto_articles(count=5)
    print(f"✅ {result['generated']} articles generated")

    print("\n3️⃣ Build site to publish...")
    try:
        from skills.site_builder.site_builder import build_all
        build_result = build_all()
        print(f"✅ Site built: {build_result.get('articles_built', 0)} articles")
    except Exception as e:
        print(f"⚠️ Build failed: {e}")

    print("\n" + "="*50)
    print("BOOST COMPLETE")
    print("="*50)


if __name__ == "__main__":
    main()
