#!/usr/bin/env python3
"""
IndexNow Submit — Soumet les URLs à Bing/Yandex pour indexation immédiate
"""
import os
import sys
import uuid
import json
import sqlite3
import requests
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))
load_dotenv()

DB_PATH = Path(__file__).parent.parent / "data" / "db" / "agent.db"
SITE_URL = os.getenv("SITE_URL", "https://hermes-affiliate-seo-agent.vercel.app").rstrip("/")

# IndexNow API endpoint
INDEXNOW_API = "https://api.indexnow.org/indexnow"


def get_or_create_indexnow_key() -> str:
    """Génère ou récupère la clé IndexNow."""
    key = os.getenv("INDEXNOW_KEY", "")

    if key:
        return key

    # Générer une nouvelle clé UUID
    key = str(uuid.uuid4())

    # Sauvegarder dans .env
    env_path = Path(__file__).parent.parent / ".env"
    try:
        with open(env_path) as f:
            env_lines = f.readlines()

        # Ajouter la clé si pas présente
        if not any("INDEXNOW_KEY" in line for line in env_lines):
            with open(env_path, 'a') as f:
                f.write(f"\nINDEXNOW_KEY={key}\n")
            print(f"✅ INDEXNOW_KEY generated and saved to .env")
    except Exception as e:
        print(f"⚠️ Could not save INDEXNOW_KEY: {e}")

    return key


def create_verification_file(key: str):
    """Crée le fichier de verification public/{key}.txt"""
    public_dir = Path(__file__).parent.parent / "public"
    public_dir.mkdir(parents=True, exist_ok=True)

    verification_file = public_dir / f"{key}.txt"

    with open(verification_file, 'w') as f:
        f.write(key)

    print(f"✅ Verification file created: public/{key}.txt")
    return verification_file


def get_article_urls(limit: int = 10) -> list:
    """Récupère les URLs des articles publiés."""
    if not DB_PATH.exists():
        return []

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    c.execute("""
        SELECT slug, created_at
        FROM articles
        WHERE status='published'
        ORDER BY created_at DESC
        LIMIT ?
    """, (limit,))

    urls = []
    for row in c.fetchall():
        slug = row["slug"]
        url = f"{SITE_URL}/articles/{slug}/"
        urls.append(url)

    conn.close()
    return urls


def submit_to_indexnow(urls: list, key: str) -> dict:
    """Soumet les URLs à IndexNow."""
    if not urls:
        return {"status": "skip", "message": "No URLs to submit"}

    host = SITE_URL.replace("https://", "").replace("http://", "").split("/")[0]
    key_location = f"{SITE_URL}/{key}.txt"

    payload = {
        "host": host,
        "key": key,
        "keyLocation": key_location,
        "urlList": urls[:10]  # Max 10 URLs par requête
    }

    print(f"📡 Submitting {len(payload['urlList'])} URLs to IndexNow...")

    try:
        response = requests.post(
            INDEXNOW_API,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=15
        )

        if response.status_code == 200:
            print(f"✅ IndexNow accepted {len(payload['urlList'])} URLs")
            return {
                "status": "success",
                "submitted": len(payload['urlList']),
                "response": response.text
            }
        elif response.status_code == 202:
            print(f"✅ IndexNow accepted (queued)")
            return {
                "status": "success",
                "submitted": len(payload['urlList']),
                "response": "queued"
            }
        else:
            print(f"⚠️ IndexNow returned {response.status_code}: {response.text}")
            return {
                "status": "error",
                "code": response.status_code,
                "response": response.text
            }

    except Exception as e:
        print(f"❌ IndexNow error: {e}")
        return {"status": "error", "message": str(e)}


def log_submission(submitted: int, result: dict):
    """Log la soumission dans la DB."""
    try:
        conn = sqlite3.connect(str(DB_PATH))
        c = conn.cursor()

        # Créer table si pas existante
        c.execute("""
            CREATE TABLE IF NOT EXISTS indexnow_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                submitted_at TEXT,
                urls_count INTEGER,
                response_status TEXT,
                response_text TEXT
            )
        """)

        c.execute("""
            INSERT INTO indexnow_submissions
            (submitted_at, urls_count, response_status, response_text)
            VALUES (?, ?, ?, ?)
        """, (datetime.now().isoformat(), submitted, result.get("status", "unknown"), str(result.get("response", ""))[:200]))

        conn.commit()
        conn.close()

    except Exception as e:
        print(f"⚠️ Could not log submission: {e}")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="IndexNow Submit")
    parser.add_argument("--limit", type=int, default=10,
                       help="Max URLs to submit (default: 10)")
    parser.add_argument("--setup", action="store_true",
                       help="Setup IndexNow key and verification file")

    args = parser.parse_args()

    print("\n" + "="*50)
    print("INDEXNOW — Bing/Yandex Immediate Indexing")
    print("="*50 + "\n")

    # Setup mode
    if args.setup:
        key = get_or_create_indexnow_key()
        create_verification_file(key)
        print(f"\n✅ Setup complete!")
        print(f"   Key: {key}")
        print(f"   Verification file: public/{key}.txt")
        print(f"   Next: Deploy the site to Vercel")
        return

    # Get or create key
    key = get_or_create_indexnow_key()
    create_verification_file(key)

    # Get article URLs
    urls = get_article_urls(limit=args.limit)

    if not urls:
        print("⚠️ No published articles found")
        return

    # Submit to IndexNow
    result = submit_to_indexnow(urls, key)

    if result.get("status") == "success":
        log_submission(result["submitted"], result)

    print("\n" + "="*50)

    return result


if __name__ == "__main__":
    main()
