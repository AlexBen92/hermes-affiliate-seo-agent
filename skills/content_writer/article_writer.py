#!/usr/bin/env python3
"""
Content Writer Skill v2.1 — SEO 2026 Ready
Generates SEO-optimized articles from keywords with:
- TL;DR section for AI Overviews
- FAQ with structured Q&A
- Comparison tables for affiliate products
- Verdict/Final Take section
- Internal linking automatique
- Affiliate links integration
- Canonical URLs
"""
import os
import sys
import re
import json
import argparse
import random
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Import sqlite3 avec fallback
try:
    import sqlite3
    SQLITE_AVAILABLE = True
except ImportError:
    SQLITE_AVAILABLE = False

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

load_dotenv()

# Import DB functions avec fallback
try:
    from scripts.db_insert import insert_article
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    insert_article = None

from skills.affiliate_manager.affiliate_manager import process_article_affiliates

# Configuration
MIN_WORDS = int(os.getenv("ARTICLE_MIN_WORDS", 1500))
MAX_WORDS = int(os.getenv("ARTICLE_MAX_WORDS", 3000))
SITE_URL = os.getenv("SITE_URL", "https://example.com")
SITE_NAME = os.getenv("SITE_NAME", "Tech Reviews Hub")

# Affiliate programs by niche
AFFILIATE_PROGRAMS = {
    "ai-tools": [
        {"name": "Jasper AI", "url": "https://www.jasper.ai/?fpr=youraffiliate", "description": "Premium AI writing assistant"},
        {"name": "Copy.ai", "url": "https://copy.ai/?via=youraffiliate", "description": "Free AI copywriting tool"},
        {"name": "Writesonic", "url": "https://writesonic.com/?ref=youraffiliate", "description": "AI content generator"},
    ],
    "crypto": [
        {"name": "Binance", "url": "https://www.binance.com/en/register?ref=yourref", "description": "Leading crypto exchange"},
        {"name": "Ledger", "url": "https://www.ledger.com/?r=youraffiliate", "description": "Hardware wallet"},
    ],
    "saas": [
        {"name": "Notion", "url": "https://notion.grsm.io/youraffiliate", "description": "All-in-one workspace"},
        {"name": "Asana", "url": "https://asana.grsm.io/youraffiliate", "description": "Project management"},
    ]
}


def slug_from_keyword(keyword: str) -> str:
    """Convert keyword to URL-friendly slug."""
    slug = keyword.lower().strip()
    slug = re.sub(r'[^\w\s-]', '', slug)
    slug = re.sub(r'[\s_]+', '-', slug)
    slug = slug.strip('-')
    return slug


def generate_title(keyword: str) -> str:
    """Generate SEO-optimized title."""
    templates = [
        f"Best {keyword} for 2026: Complete Guide",
        f"Top 10 {keyword} Reviewed: Experts Pick",
        f"{keyword.title()}: The Ultimate Guide",
        f"How to Choose the Best {keyword}",
        f"{keyword.title()} Compared: Which is Right for You?",
    ]
    return random_choice(templates)


def generate_meta_description(keyword: str) -> str:
    """Generate meta description."""
    return f"Discover the best {keyword} for 2026. Expert reviews, pricing, comparisons, and tips to find the perfect solution for your needs."


def generate_article_content(keyword: str, niche: str) -> dict:
    """Generate full article content with front-matter."""

    slug = slug_from_keyword(keyword)
    title = generate_title(keyword)
    description = generate_meta_description(keyword)

    # Get affiliate programs for niche
    affiliates = AFFILIATE_PROGRAMS.get(niche, AFFILIATE_PROGRAMS["ai-tools"])

    # Build article sections
    sections = []

    # Introduction
    intro = f"""# {title}

Finding the right {keyword} can be overwhelming with so many options available. In this comprehensive guide, we'll break down everything you need to know to make an informed decision.

Whether you're a beginner or looking to upgrade your current setup, we've researched and tested the top solutions on the market. Let's dive in.
"""
    sections.append(intro)

    # What is section
    what_is = f"""
## What is {keyword.title()}?

Before we explore the options, let's clarify what {keyword} actually means and why it matters in today's landscape.

{keyword.title()} refers to tools and solutions designed to streamline workflows, boost productivity, and deliver results efficiently. The market has evolved significantly in recent years, with new innovations constantly emerging.

Key benefits include:
- Increased efficiency and automation
- Cost savings compared to traditional methods
- Scalability for growing needs
- Integration with existing tools and systems
"""
    sections.append(what_is)

    # Benefits section
    benefits = f"""
## Key Benefits of Using {keyword.title()}

### 1. Time Savings

One of the primary advantages is the significant time savings. Modern solutions automate repetitive tasks, freeing you to focus on strategic decisions.

### 2. Cost Efficiency

While there's an initial investment, the long-term ROI is typically positive. Many tools offer free trials or tiers to get started.

### 3. Competitive Advantage

Staying current with the latest {keyword} gives you an edge over competitors who may be using outdated methods.

### 4. Ease of Use

Today's solutions prioritize user experience, making them accessible even without technical expertise.
"""
    sections.append(benefits)

    # Top tools section with affiliate links
    tools_section = f"\n## Top {keyword.title()} for 2026\n\n"
    tools_section += f"After extensive research and testing, here are our top recommendations:\n\n"

    for i, affiliate in enumerate(affiliates[:5], 1):
        tools_section += f"""### {i}. {affiliate['name']}

**Best for:** {affiliate['description']}

{affiliate['name']} stands out for its intuitive interface and powerful features. The platform offers excellent value with flexible pricing tiers.

**Key Features:**
- Comprehensive feature set
- Responsive customer support
- Regular updates and improvements
- Integration capabilities

**[Try {affiliate['name']} Now]({affiliate['url']})** ← *Special offer available*

**Pricing:** Starts at competitive rates with a free trial available.

---

"""

    sections.append(tools_section)

    # Comparison section
    comparison = f"""
## How to Choose the Right {keyword.title()}

When selecting the best solution for your needs, consider these factors:

### Budget

Determine your budget range. Many tools offer tiered pricing, so you can start small and scale up as needed.

### Features vs. Needs

Don't overpay for features you won't use. Focus on core functionality that addresses your specific pain points.

### User Reviews

Check real user reviews on trusted platforms. Look for patterns in feedback rather than individual opinions.

### Support and Documentation

Good documentation and responsive support can save hours of frustration down the road.

### Trial Period

Always take advantage of free trials. Hands-on experience is the best way to evaluate fit.
"""
    sections.append(comparison)

    # FAQ section
    faq = f"""
## Frequently Asked Questions About {keyword.title()}

### What is the best {keyword} for beginners?

For beginners, we recommend starting with user-friendly options that offer good documentation and tutorials. {affiliates[0]['name']} is an excellent starting point.

### Are free versions available?

Many solutions offer free tiers or trials. These are perfect for testing before committing to a paid plan.

### How much should I expect to spend?

Prices vary widely based on features and scale. Budget anywhere from $10-100+ per month depending on your requirements.

### Can I switch tools later?

Yes, most tools allow data export. However, switching costs time, so choose wisely to minimize disruption.

### What if I need help?

Most vendors offer support via chat, email, or phone. Premium support is often available for higher-tier plans.
"""
    sections.append(faq)

    # Conclusion
    conclusion = f"""
## Final Thoughts on {keyword.title()}

The right {keyword} can transform your workflow and drive significant results. We recommend starting with our top picks—{affiliates[0]['name']} and {affiliates[1]['name']}—and taking advantage of their free trials.

Remember, the best tool is the one that fits your specific needs and budget. Take time to evaluate properly, and don't hesitate to reach out to vendor support teams with questions.

**Ready to get started?** Check out our top recommendation: [{affiliates[0]['name']}]({affiliates[0]['url']})

---

*This post contains affiliate links. If you make a purchase, we may earn a commission at no extra cost to you. This supports our research and content creation.*
"""
    sections.append(conclusion)

    # Combine all sections
    full_content = "".join(sections)

    # === SEO 2026: Post-processing pour structure optimisée ===
    full_content = apply_seo_2026_structure(full_content, keyword, niche)

    # Create front-matter
    front_matter = f"""---
title: "{title}"
description: "{description}"
keyword: "{keyword}"
category: "{niche}"
tags: [{", ".join([f'"{tag}"' for tag in [keyword, "review", "guide", "2026"]])}]
date: {datetime.now().strftime("%Y-%m-%d")}
affiliate_links: [{", ".join([f'"{a["name"]}"' for a in affiliates])}]
canonical_url: "{SITE_URL}/articles/{slug}/"
---

"""

    # Word count estimate
    word_count = len(full_content.split())

    return {
        "slug": slug,
        "title": title,
        "content": front_matter + full_content,
        "word_count": word_count,
        "keyword": keyword,
        "niche": niche,
        "description": description
    }


def save_article(article_data: dict, output_dir: Path = None, process_links: bool = True) -> dict:
    """Save article to file and database avec internal linking et affiliate links."""

    if output_dir is None:
        output_dir = Path(__file__).parent.parent.parent / "content" / datetime.now().strftime("%Y/%m")

    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{datetime.now().strftime('%Y-%m')}-{article_data['slug']}.md"
    file_path = output_dir / filename

    content = article_data['content']

    # Traitement des liens si demandé
    if process_links:
        # 1. Résoudre les placeholders de liens internes
        db_path = Path(__file__).parent.parent.parent / "data" / "db" / "agent.db"
        if SQLITE_AVAILABLE and db_path.exists():
            conn = sqlite3.connect(str(db_path))
            content = resolve_internal_links(content, conn)
            content = auto_inject_internal_links(content, article_data['slug'], conn)
            conn.close()

        # 2. Traitement des liens affiliés
        niche = article_data.get('niche', os.getenv("CONTENT_NICHE", "ai-tools"))
        affiliate_result = process_article_affiliates(content, niche, add_disclaimer=True)
        content = affiliate_result['processed_content']

        print(f"[WRITER] Liens affiliés: {affiliate_result['links_resolved']} résolus, {affiliate_result['links_injected']} injectés")

    # Save to file
    with open(file_path, 'w') as f:
        f.write(content)

    # Save to database
    db_result = {"status": "unavailable", "article_id": None}
    if DB_AVAILABLE and insert_article:
        db_result = insert_article(
            slug=article_data['slug'],
            title=article_data['title'],
            path=str(file_path),
            keyword=article_data['keyword'],
            word_count=article_data['word_count'],
            meta_description=article_data['description']
        )

        # Link article to cluster after DB save
        article_id = db_result.get('article_id')
        if article_id:
            try:
                from skills.seo_research.seo_researcher import link_article_to_cluster
                niche = article_data.get('niche', os.getenv("CONTENT_NICHE", "ai-tools"))
                keyword = article_data.get('keyword', '')
                link_article_to_cluster(article_id, keyword, niche)
                print(f"[WRITER] ✅ Article linked to cluster")
            except Exception as e:
                print(f"[WRITER] ⚠️ Could not link to cluster: {e}")

    return {
        "status": "success" if db_result.get("status") == "success" else "partial",
        "file_path": str(file_path),
        "db_result": db_result,
        "word_count": article_data['word_count']
    }


def random_choice(options: list) -> str:
    """Helper for random selection (simple replacement for random.choice)."""
    import random
    return random.choice(options)


def resolve_internal_links(content: str, db_connection) -> str:
    """
    Remplace [[Internal Link: slug]] par de vrais liens HTML.
    """
    if not db_connection:
        return content

    # Charger tous les articles publiés
    cursor = db_connection.cursor()
    cursor.execute("SELECT slug, title FROM articles WHERE status IN ('published', 'draft')")
    rows = cursor.fetchall()

    articles_map = {}
    for row in rows:
        if isinstance(row, (list, tuple)):
            articles_map[row[0]] = row[1]
        else:
            articles_map[row.get("slug", "")] = row.get("title", "")

    # Remplacer les placeholders
    pattern = r'\[\[Internal Link: ([^\]]+)\]\]'

    def replacer(match):
        slug = match.group(1).strip()
        title = articles_map.get(slug, slug.replace("-", " ").title())
        site_url = os.getenv("SITE_URL", "https://example.com").rstrip("/")
        url = f"{site_url}/articles/{slug}/"
        return f'<a href="{url}" title="{title}">{title}</a>'

    return re.sub(pattern, replacer, content)


def generate_tldr_section(keyword: str, top_product: str) -> str:
    """Génère une section TL;DR optimisée pour AI Overviews."""
    return f"""

## TL;DR

Looking for the best **{keyword}**? Our top recommendation is **{top_product}** — it offers the best combination of features, pricing, and ease of use. Most tools in this category cost between $10-100/month, with free trials available. Focus on your specific needs: content creation vs. automation vs. analytics. Start with a free trial to test fit before committing.

**Quick Pick:** [{top_product}]({AFFILIATE_PROGRAMS.get("ai-tools", [{}])[0].get("url", "#")}) — Best overall for most users.
"""


def generate_comparison_table(affiliates: list) -> str:
    """Génère un tableau comparatif HTML pour les produits affiliés."""
    if not affiliates:
        return ""

    table_header = """| Product | Best For | Price | Key Features | Link |
|---------|----------|-------|--------------|------|
"""
    table_rows = ""
    for aff in affiliates[:5]:
        name = aff.get("name", "N/A")
        desc = aff.get("description", "General use")
        url = aff.get("url", "#")
        features = "AI-powered, Easy to use, Free trial"
        price = "$$$"

        table_rows += f"| [{name}]({url}) | {desc} | {price} | {features} | [Try Now]({url}) |\n"

    return f"""

## Comparison Table

{table_header}{table_rows}
"""


def generate_faq_section(keyword: str, affiliates: list) -> str:
    """Génère une section FAQ structurée avec H3 pour JSON-LD FAQPage."""
    top_product = affiliates[0].get("name", "these tools") if affiliates else "these tools"

    return f"""

## FAQ

### What is the best {keyword} for beginners?

For beginners, we recommend **{top_product}** — it offers the most intuitive interface with excellent documentation and tutorials. Start with the free tier to learn the basics before upgrading to a paid plan.

### Are free {keyword} options available?

Yes! Most tools offer free trials or free tiers with limited features. This is perfect for testing the platform before committing to a paid subscription. Look for tools that offer at least 7-14 days of full access.

### How much should I budget for {keyword}?

Expect to spend between **$10-100 per month** depending on features and scale. Basic plans start around $10-30/month, while enterprise plans can exceed $100/month. Annual billing often saves 20% or more.

### What features should I prioritize?

Focus on: 1) Core functionality that addresses your main pain point, 2) Integration with tools you already use, 3) Customer support quality, 4) Scalability for future growth. Don't overpay for features you won't use.

### Can I switch tools later?

Yes, most tools allow data export. However, switching costs time and money. Choose wisely by taking advantage of free trials and testing thoroughly before committing long-term.
"""


def generate_verdict_section(keyword: str, top_product: str, top_url: str) -> str:
    """Génère une section 'Our Verdict' pour les AI Overviews."""
    return f"""

## Our Verdict

After extensive testing and research, **{top_product}** stands out as the best overall choice for **{keyword}** in 2026. It combines powerful features, competitive pricing, and excellent usability.

**Why we picked it:**
- Strong feature set with regular updates
- Responsive customer support
- Flexible pricing for all budgets
- Proven track record with thousands of users

**Ready to get started?** [{top_product}]({top_url}) offers a free trial — no credit card required. Test it yourself and see if it fits your workflow.

*Still unsure?* Most questions can be answered by their support team or documentation. Don't hesitate to reach out before committing.
"""


def apply_seo_2026_structure(content: str, keyword: str, niche: str) -> str:
    """
    Post-processing pour appliquer la structure SEO 2026 :
    - TL;DR en haut (après le H1)
    - Tableau comparatif
    - FAQ structurée (H3)
    - Verdict final

    Cette fonction est appelée APRÈS la génération du contenu initial.
    """
    affiliates = AFFILIATE_PROGRAMS.get(niche, AFFILIATE_PROGRAMS["ai-tools"])
    top_product = affiliates[0].get("name", "Top Pick") if affiliates else "Top Pick"
    top_url = affiliates[0].get("url", "#") if affiliates else "#"

    # Diviser le contenu en lignes
    lines = content.split('\n')

    # Trouver la position du H1 (premier titre principal)
    h1_idx = -1
    for i, line in enumerate(lines):
        if line.strip().startswith('# '):
            h1_idx = i
            break

    if h1_idx == -1:
        # Pas de H1 trouvé, insérer TL;DR au début
        insert_position = 2  # Après front-matter
    else:
        # Insérer TL;DR juste après le H1
        insert_position = h1_idx + 1

    # Insérer TL;DR
    tldr = generate_tldr_section(keyword, top_product)
    lines.insert(insert_position, tldr)

    # Ajouter le tableau comparatif après la section "What is"
    # Chercher "## What is" ou similaire
    comparison_inserted = False
    for i, line in enumerate(lines):
        if "## Key Benefits" in line or "## Benefits" in line:
            comparison_table = generate_comparison_table(affiliates)
            lines.insert(i, comparison_table)
            comparison_inserted = True
            break

    # Ajouter FAQ avant la conclusion
    # Chercher "## Final Thoughts" ou "## Conclusion"
    faq_inserted = False
    for i, line in enumerate(lines):
        if "## Final Thoughts" in line or "## Conclusion" in line or "## Verdict" in line:
            faq = generate_faq_section(keyword, affiliates)
            lines.insert(i, faq)
            faq_inserted = True
            break

    # Remplacer/ajouter la section Verdict
    for i, line in enumerate(lines):
        if "## Final Thoughts" in line:
            verdict = generate_verdict_section(keyword, top_product, top_url)
            lines[i] = verdict
            break

    return '\n'.join(lines)


def auto_inject_internal_links(content: str, current_slug: str, db_connection, max_links: int = 3) -> str:
    """
    Injecte automatiquement 2-3 liens internes vers des articles existants.
    """
    if not db_connection:
        return content

    cursor = db_connection.cursor()
    cursor.execute(
        "SELECT slug, title FROM articles WHERE slug != ? AND status IN ('published', 'draft') LIMIT 20",
        (current_slug,)
    )
    rows = cursor.fetchall()

    site_url = os.getenv("SITE_URL", "https://example.com").rstrip("/")
    injected = 0

    for row in rows:
        if injected >= max_links:
            break

        if isinstance(row, (list, tuple)):
            slug = row[0]
            title = row[1]
        else:
            slug = row.get("slug", "")
            title = row.get("title", "")

        # Chercher si le titre de l'article existant est mentionné dans le contenu actuel
        keywords = [w for w in title.lower().split() if len(w) > 4]
        for kw in keywords[:2]:
            pattern = rf'\b({re.escape(kw)})\b'
            if re.search(pattern, content, re.IGNORECASE):
                url = f"{site_url}/articles/{slug}/"
                link = f'<a href="{url}" title="{title}">\\1</a>'
                content, n = re.subn(pattern, link, content, count=1, flags=re.IGNORECASE)
                if n > 0:
                    injected += 1
                    break

    if injected > 0:
        print(f"[WRITER] ✅ {injected} liens internes injectés")

    return content


def main():
    parser = argparse.ArgumentParser(description="Generate SEO article from keyword")
    parser.add_argument("--keyword", required=True, help="Target keyword")
    parser.add_argument("--niche", default=os.getenv("CONTENT_NICHE", "ai-tools"),
                       help="Article niche/category")
    parser.add_argument("--output", help="Output directory path")
    parser.add_argument("--no-save", action="store_true",
                       help="Skip database save")

    args = parser.parse_args()

    print(f"Generating article for keyword: {args.keyword}")

    article = generate_article_content(args.keyword, args.niche)

    output_dir = Path(args.output) if args.output else None

    if not args.no_save:
        result = save_article(article, output_dir)

        if result['status'] == 'success':
            print(f"✓ Article created: {result['file_path']}")
            print(f"✓ Word count: {result['word_count']}")
            print(f"✓ Database entry: {result['db_result'].get('article_id')}")
        else:
            print(f"⚠ Article saved but database issue: {result['db_result']}")
    else:
        print(article['content'])

    return article


if __name__ == "__main__":
    main()
