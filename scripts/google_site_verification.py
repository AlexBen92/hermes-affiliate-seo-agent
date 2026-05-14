#!/usr/bin/env python3
"""
Google Site Verification File Generator
Génère le fichier de vérification HTML pour Google Search Console
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

PUBLIC_DIR = Path(__file__).parent.parent / "public"
GOOGLE_TOKEN = os.getenv("GOOGLE_SITE_VERIFICATION_TOKEN", "")


def generate_verification_file():
    """Génère le fichier de vérification Google."""

    if not GOOGLE_TOKEN:
        print("⚠️ GOOGLE_SITE_VERIFICATION_TOKEN not set in .env")
        print("\nTo get your token:")
        print("1. Go to https://search.google.com/search-console")
        print("2. Add your site as URL prefix")
        print("3. Choose 'HTML file' verification method")
        print("4. Copy the filename (looks like: abc123def456.html)")
        print("5. Add to .env: GOOGLE_SITE_VERIFICATION_TOKEN=abc123def456")
        return False

    verification_file = PUBLIC_DIR / f"{GOOGLE_TOKEN}.html"

    # Google requires the exact token as the file content
    with open(verification_file, 'w') as f:
        f.write(f"google-site-verification: {GOOGLE_TOKEN}.html")

    print(f"✅ Google verification file created: public/{GOOGLE_TOKEN}.html")
    print(f"   Next: Click 'Verify' in Google Search Console")
    return True


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Google Site Verification File Generator")
    parser.add_argument("--token", help="Google verification token (overrides .env)")

    args = parser.parse_args()

    token = args.token or GOOGLE_TOKEN

    if not token:
        print("⚠️ No token provided. Use --token or set GOOGLE_SITE_VERIFICATION_TOKEN in .env")
        print("\nExample: python google_site_verification.py --token abc123def456")
        return False

    # Override env if token provided via CLI
    if args.token:
        global GOOGLE_TOKEN
        GOOGLE_TOKEN = token

    verification_file = PUBLIC_DIR / f"{token}.html"

    with open(verification_file, 'w') as f:
        f.write(f"google-site-verification: {token}.html")

    print(f"✅ Google verification file created: public/{token}.html")
    print(f"   Next: Click 'Verify' in Google Search Console")

    return True


if __name__ == "__main__":
    main()
