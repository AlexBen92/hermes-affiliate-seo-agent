#!/usr/bin/env python3
"""
Publish All Drafts — Passe tous les articles draft → published
"""
import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent.parent / "data" / "db" / "agent.db"

def publish_drafts():
    if not DB_PATH.exists():
        print(f"❌ DB not found: {DB_PATH}")
        return {"published": 0}

    conn = sqlite3.connect(str(DB_PATH))
    c = conn.cursor()

    # Compter les drafts
    c.execute("SELECT COUNT(*) FROM articles WHERE status='draft'")
    draft_count = c.fetchone()[0]

    if draft_count == 0:
        print("✅ No draft articles to publish")
        conn.close()
        return {"published": 0}

    print(f"📝 Found {draft_count} draft articles")

    # Publier
    c.execute("""
        UPDATE articles
        SET status='published'
        WHERE status='draft'
    """)

    published = c.rowcount
    conn.commit()
    conn.close()

    print(f"✅ Published {published} articles")

    # Rebuild site
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from skills.site_builder.site_builder import build_all
        result = build_all()
        print(f"🏗️ Site rebuilt: {result.get('articles_built', 0)} articles")
    except Exception as e:
        print(f"⚠️ Site rebuild failed: {e}")

    return {"published": published}

if __name__ == "__main__":
    publish_drafts()
