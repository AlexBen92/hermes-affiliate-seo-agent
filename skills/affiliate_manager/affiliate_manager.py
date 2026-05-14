#!/usr/bin/env python3
"""
Affiliate Manager v2.0 — Gestion des liens d'affiliation
Charge les programmes depuis data/affiliate_links.json et remplace les placeholders
"""
import os
import sys
import re
import json
from pathlib import Path

# Ajouter le répertoire parent au path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Chemin vers le fichier de configuration
AFFILIATE_LINKS_FILE = Path(__file__).parent.parent.parent / "data" / "affiliate_links.json"

# Registry fallback (si fichier pas trouvé)
FALLBACK_REGISTRY = {
    "ai-tools": {
        "jasper": {
            "url": "https://www.jasper.ai/?fpr=hermes",
            "display": "Jasper AI"
        },
        "copy.ai": {
            "url": "https://www.copy.ai/?via=hermes",
            "display": "Copy.ai"
        },
    },
}


def load_affiliate_links() -> dict:
    """Charge les liens affiliés depuis le fichier JSON."""
    if AFFILIATE_LINKS_FILE.exists():
        try:
            with open(AFFILIATE_LINKS_FILE) as f:
                return json.load(f)
        except Exception as e:
            print(f"[AFFILIATE] Error loading affiliate_links.json: {e}")
            return FALLBACK_REGISTRY
    else:
        print(f"[AFFILIATE] affiliate_links.json not found, using fallback")
        return FALLBACK_REGISTRY


def get_niche_links(niche: str) -> dict:
    """Retourne les liens pour une niche donnée."""
    all_links = load_affiliate_links()
    # Normaliser la clé de niche
    niche = niche.replace("-", "").lower()
    for key in all_links:
        if key.replace("-", "").lower() == niche:
            return all_links[key]
    # Fallback vers ai-tools
    return all_links.get("ai-tools", {})


def list_missing_affiliates(niche: str = None) -> dict:
    """
    Retourne les produits encore en PLACEHOLDER.
    Permet à l'utilisateur de savoir quoi remplir en priorité.
    """
    all_links = load_affiliate_links()
    missing = {}
    total = 0
    placeholders = 0

    for niche_key, products in all_links.items():
        niche_missing = []
        for product, url in products.items():
            total += 1
            if "PLACEHOLDER" in str(url).upper():
                placeholders += 1
                niche_missing.append(product)

        if niche_missing:
            missing[niche_key] = niche_missing

    return {
        "total_products": total,
        "placeholders": placeholders,
        "active": total - placeholders,
        "missing_by_niche": missing
    }


def resolve_affiliate_placeholders(content: str, niche: str = None) -> str:
    """Remplace [[Affiliate: produit]] par des liens HTML."""
    if niche is None:
        niche = os.getenv("CONTENT_NICHE", "ai-tools")

    links = get_niche_links(niche)

    # Créer un mapping de recherche (nom -> url, display)
    # Clés de recherche en minuscules pour matching flexible
    search_map = {}
    for product_name, url in links.items():
        # Normaliser le nom du produit pour la recherche
        search_key = product_name.lower().strip()
        search_map[search_key] = {
            "url": url,
            "display": product_name
        }

    pattern = r'\[\[Affiliate: ([^\]]+)\]\]'

    def replacer(match):
        product = match.group(1).strip().lower()
        if product in search_map:
            info = search_map[product]
            url = info["url"]
            display = info["display"]
            return f'<a href="{url}" rel="nofollow sponsored" target="_blank">{display}</a>'
        # Fallback: essayer une recherche partielle
        for key, info in search_map.items():
            if product in key or key in product:
                return f'<a href="{info["url"]}" rel="nofollow sponsored" target="_blank">{info["display"]}</a>'
        # Garder le placeholder si non trouvé
        return match.group(0)

    return re.sub(pattern, replacer, content, flags=re.IGNORECASE)


def auto_inject_affiliate_links(content: str, niche: str = None, max_links: int = 3) -> tuple:
    """
    Injecte automatiquement les liens affiliés pour les mentions de produits.
    Retourne (content_modifié, nombre_de_liens_injectés).
    """
    if niche is None:
        niche = os.getenv("CONTENT_NICHE", "ai-tools")

    links = get_niche_links(niche)
    injected = 0

    # Trier par longueur du nom (plus long d'abord pour éviter les sous-chaînes)
    sorted_products = sorted(links.items(), key=lambda x: len(x[0]), reverse=True)

    for product, url in sorted_products:
        if injected >= max_links:
            break

        # Éviter les injections multiples et les liens déjà présents
        if url in content:
            continue

        # Chercher le nom du produit comme mot entier
        pattern = rf'\b({re.escape(product)})\b'

        replacement = f'<a href="{url}" rel="nofollow sponsored" target="_blank">{product}</a>'
        content, count = re.subn(pattern, replacement, content, count=1, flags=re.IGNORECASE)

        if count > 0:
            injected += 1

    return content, injected


def get_affiliate_disclaimer() -> str:
    """Retourne le disclaimer légal à insérer dans les articles."""
    return """
<div class="affiliate-disclaimer" style="background:#f8f9fa;border-left:4px solid #007bff;padding:12px;margin:20px 0;font-size:0.9em;color:#666;">
    <strong>📝 Disclosure:</strong> This article contains affiliate links.
    We may earn a commission if you purchase through our links, at no extra cost to you.
    We only recommend products we have tested and believe in.
</div>
"""


def process_article_affiliates(content: str, niche: str = None, add_disclaimer: bool = True) -> dict:
    """
    Traite un article complet: résolution des placeholders + auto-injection + disclaimer.
    """
    result = {
        "original_content": content,
        "processed_content": content,
        "links_resolved": 0,
        "links_injected": 0
    }

    # 1. Résoudre les placeholders
    content = resolve_affiliate_placeholders(content, niche)
    # Compter les liens sponsorisés (approximation)
    result["links_resolved"] = content.count('rel="nofollow sponsored"')

    # 2. Auto-injection
    content, injected = auto_inject_affiliate_links(content, niche, max_links=3)
    result["links_injected"] = injected

    # 3. Ajouter disclaimer si demandé et s'il y a des liens
    if add_disclaimer and (result["links_resolved"] > 0 or injected > 0):
        disclaimer = get_affiliate_disclaimer()
        # Insérer après le premier paragraphe ou après les headers
        lines = content.split('\n')
        insert_pos = 0
        for i, line in enumerate(lines):
            if line.strip().startswith('<h1>') or line.strip().startswith('<h2>'):
                insert_pos = i + 1
            elif line.strip().startswith('<p>') and insert_pos > 0:
                insert_pos = i + 1
                break

        lines.insert(insert_pos, disclaimer)
        content = '\n'.join(lines)

    result["processed_content"] = content

    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Affiliate Manager v2.0")
    parser.add_argument("--niche", default=os.getenv("CONTENT_NICHE", "ai-tools"),
                       help="Niche cible")
    parser.add_argument("--list", action="store_true",
                       help="Lister les programmes disponibles pour la niche")
    parser.add_argument("--missing", action="store_true",
                       help="Lister les programmes encore en PLACEHOLDER")
    parser.add_argument("--test", help="Tester le traitement sur un fichier")

    args = parser.parse_args()

    if args.list:
        links = get_niche_links(args.niche)
        print(f"Programmes affiliate pour '{args.niche}':")
        for product, url in links.items():
            status = "✅" if "PLACEHOLDER" not in str(url).upper() else "⚠️"
            print(f"  {status} {product}: {url}")
        return

    if args.missing:
        missing = list_missing_affiliates()
        print(f"=== AFFILIATE STATUS ===")
        print(f"Total produits: {missing['total_products']}")
        print(f"✅ Actifs: {missing['active']}")
        print(f"⚠️ Placeholders: {missing['placeholders']}")
        print()
        for niche, products in missing['missing_by_niche'].items():
            print(f"{niche}:")
            for p in products:
                print(f"  - {p}")
        return

    if args.test:
        from pathlib import Path
        test_file = Path(args.test)
        if test_file.exists():
            with open(test_file) as f:
                content = f.read()
            result = process_article_affiliates(content, args.niche)
            print(f"Liens résolus: {result['links_resolved']}")
            print(f"Liens injectés: {result['links_injected']}")
            print("\n--- Contenu traité ---")
            print(result['processed_content'][:500] + "...")
        else:
            print(f"Fichier non trouvé: {args.test}")

    return


if __name__ == "__main__":
    main()
