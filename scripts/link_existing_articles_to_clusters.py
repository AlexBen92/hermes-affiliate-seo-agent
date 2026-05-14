#!/usr/bin/env python3
"""
Link Existing Articles to Clusters
Lie les articles existants à leurs topical clusters
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "db" / "agent.db"


def link_articles_to_clusters():
    if not DB_PATH.exists():
        print(f"❌ DB not found: {DB_PATH}")
        return {"linked": 0}

    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Récupérer tous les articles publiés
    c.execute("""
        SELECT id, slug, title, keyword
        FROM articles
        WHERE status='published'
    """)
    articles = c.fetchall()

    if not articles:
        print("✅ No published articles to link")
        conn.close()
        return {"linked": 0}

    print(f"📝 Found {len(articles)} published articles")

    # Récupérer tous les clusters
    c.execute("SELECT id, cluster_name, niche FROM topic_clusters")
    clusters = c.fetchall()

    linked = 0

    for article in articles:
        article_id = article["id"]
        slug = article["slug"]
        keyword = article["keyword"] or ""

        # Trouver le cluster le plus probable (par niche ou par mot-clé)
        best_cluster = None

        # 1. Chercher par keyword exact dans cluster_articles
        c.execute("""
            SELECT ca.cluster_id
            FROM cluster_articles ca
            JOIN topic_clusters tc ON tc.id = ca.cluster_id
            WHERE ca.keyword = ? AND ca.status = 'planned'
            LIMIT 1
        """, (keyword,))
        row = c.fetchone()
        if row:
            best_cluster = row["cluster_id"]
        else:
            # 2. Chercher par niche (article sans site_id, on utilise CONTENT_NICHE)
            # Par défaut on prend le premier cluster
            if clusters:
                best_cluster = clusters[0]["id"]

        if best_cluster:
            # Mettre à jour cluster_articles
            c.execute("""
                UPDATE cluster_articles
                SET article_id = ?, status = 'covered'
                WHERE cluster_id = ? AND keyword = ?
            """, (article_id, best_cluster, keyword))

            if c.rowcount == 0:
                # Si aucune entrée n'existe, en créer une
                c.execute("""
                    INSERT INTO cluster_articles (cluster_id, article_id, keyword, status)
                    VALUES (?, ?, ?, 'covered')
                """, (best_cluster, article_id, keyword))

            linked += c.rowcount
            print(f"  ✅ Linked '{slug}' to cluster {best_cluster}")

    conn.commit()
    conn.close()

    print(f"✅ Linked {linked} articles to clusters")
    return {"linked": linked}


if __name__ == "__main__":
    link_articles_to_clusters()
