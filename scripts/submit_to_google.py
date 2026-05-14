#!/usr/bin/env python3
"""
Submit Sitemap to Google
Ping Google pour indexer le sitemap
"""
import os
import sys
import requests
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))
load_dotenv()

SITE_URL = os.getenv("SITE_URL", "https://hermes-affiliate-seo-agent.vercel.app").rstrip("/")

# URL de ping Google
GOOGLE_PING_URL = "https://www.google.com/ping"

SITEMAP_URL = f"{SITE_URL}/sitemap.xml"


def submit_to_google() -> dict:
    """Soumet le sitemap à Google via ping."""

    params = {"sitemap": SITEMAP_URL}

    print(f"📡 Verifying sitemap for Google...")
    print(f"   Sitemap: {SITEMAP_URL}")

    # D'abord vérifier que le sitemap est accessible
    try:
        check = requests.head(SITEMAP_URL, timeout=10)
        if check.status_code == 200:
            print(f"✅ Sitemap is accessible (HTTP {check.status_code})")
        else:
            print(f"⚠️ Sitemap returned HTTP {check.status_code}")
            return {"status": "error", "sitemap_status": check.status_code}
    except Exception as e:
        print(f"❌ Sitemap not accessible: {e}")
        return {"status": "error", "message": str(e)}

    # Tenter le ping Google (note: Google a déprécié ce endpoint)
    try:
        response = requests.get(GOOGLE_PING_URL, params=params, timeout=15)

        if response.status_code == 200:
            print(f"✅ Google ping successful (though endpoint is deprecated)")

    except Exception:
        print(f"ℹ️ Google ping endpoint deprecated (expected)")

    # Loguer dans la DB
    try:
        import sqlite3
        db_path = Path(__file__).parent.parent / "data" / "db" / "agent.db"
        conn = sqlite3.connect(str(db_path))
        c = conn.cursor()

        c.execute("""
            CREATE TABLE IF NOT EXISTS sitemap_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sitemap_url TEXT,
                submitted_at TEXT,
                verified INTEGER
            )
        """)

        c.execute("""
            INSERT INTO sitemap_submissions (sitemap_url, submitted_at, verified)
            VALUES (?, ?, 1)
        """, (SITEMAP_URL, datetime.now().isoformat()))

        conn.commit()
        conn.close()

    except Exception as e:
        print(f"⚠️ Could not log to DB: {e}")

    return {
        "status": "success",
        "sitemap_url": SITEMAP_URL,
        "verified": True
    }


def main():
    print("\n" + "="*50)
    print("HERMÈS — Google Sitemap Submission")
    print("="*50 + "\n")

    result = submit_to_google()

    print("\n" + "="*50)
    print("ℹ️ Also submit manually in Google Search Console:")
    print("   https://search.google.com/search-console")
    print("="*50 + "\n")

    return result


if __name__ == "__main__":
    main()
