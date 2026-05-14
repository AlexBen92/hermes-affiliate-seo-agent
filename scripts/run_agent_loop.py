#!/usr/bin/env python3
"""
Main Agent Loop Orchestrator
Coordinates the full workflow: research → write → build → distribute → report
"""
import os
import sys
import time
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Add scripts directory to path
sys.path.insert(0, str(Path(__file__).parent))

load_dotenv()

# Configuration
CONTENT_NICHE = os.getenv("CONTENT_NICHE", "ai-tools")
SITE_URL = os.getenv("SITE_URL", "https://example.com")
REPORT_INTERVAL_HOURS = int(os.getenv("REPORT_INTERVAL_HOURS", "4"))

# Import modules
from db_manager import get_db


class AgentOrchestrator:
    """Main agent orchestrator."""

    def __init__(self):
        self.db = get_db()
        self.niche = CONTENT_NICHE
        self.running = True

    def log(self, level: str, message: str):
        """Log to database and console."""
        timestamp = datetime.now().isoformat()
        log_entry = f"[{timestamp}] [{level}] {message}"
        print(log_entry)
        self.db.log(level, message, "agent_loop")

    def research_keywords(self) -> dict:
        """Run keyword research."""
        self.log("INFO", f"Starting keyword research for niche: {self.niche}")

        try:
            # Import here to avoid circular dependency
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from skills.seo_research.seo_researcher import discover_keywords, save_keywords_to_db

            keywords = discover_keywords(self.niche, count=5)
            save_result = save_keywords_to_db(keywords)

            self.log("INFO", f"Keyword research: {save_result['saved']} new, "
                           f"{save_result['skipped']} existing")

            return {"status": "success", "saved": save_result['saved']}

        except Exception as e:
            self.log("ERROR", f"Keyword research failed: {str(e)}")
            return {"status": "error", "message": str(e)}

    def create_article(self) -> dict:
        """
        Create an article from a cluster-prioritized keyword.
        SEO 2026: Uses topical clusters strategy for better authority.
        """
        self.log("INFO", "Looking for next keyword from topical clusters...")

        try:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from skills.seo_research.seo_researcher import (
                get_next_keyword_from_cluster,
                link_article_to_cluster,
                plan_topic_clusters
            )

            # Essayer de récupérer un keyword depuis les clusters
            cluster_kw = get_next_keyword_from_cluster(self.niche)

            if not cluster_kw:
                self.log("INFO", "No cluster keywords available - planning clusters first")
                plan_topic_clusters(self.niche)
                cluster_kw = get_next_keyword_from_cluster(self.niche)

            if not cluster_kw:
                self.log("INFO", "Still no cluster keywords - falling back to regular research")
                self.research_keywords()
                cluster_kw = get_next_keyword_from_cluster(self.niche)

            if not cluster_kw:
                self.log("WARNING", "Still no keywords available")
                return {"status": "skip", "message": "No keywords available"}

            keyword = cluster_kw['keyword']
            cluster_name = cluster_kw.get('cluster_name', 'Unknown')
            cluster_slug = cluster_kw.get('cluster_slug', '')

            self.log("INFO", f"Selected keyword: {keyword} "
                            f"(Cluster: {cluster_name})")

        except Exception as e:
            self.log("ERROR", f"Cluster keyword selection failed: {str(e)}")
            # Fallback à l'ancienne méthode
            keyword = self.db.get_uncovered_keyword(self.niche)
            if not keyword:
                self.research_keywords()
                keyword = self.db.get_uncovered_keyword(self.niche)
            if not keyword:
                return {"status": "skip", "message": "No keywords available"}
            keyword = keyword['keyword']
            cluster_slug = None

        # Générer l'article
        try:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from skills.content_writer.article_writer import generate_article_content, save_article

            article_data = generate_article_content(keyword, self.niche)
            save_result = save_article(article_data)

            if save_result['status'] in ['success', 'partial']:
                article_id = save_result.get('db_result', {}).get('article_id')

                # Lier l'article au cluster (topical authority)
                if article_id and cluster_slug:
                    try:
                        link_article_to_cluster(article_id, keyword, self.niche)
                    except Exception as e:
                        self.log("WARNING", f"Failed to link to cluster: {e}")

                # Mettre à jour le statut du keyword (compatibilité ancienne DB)
                if hasattr(self.db, 'update_keyword_status'):
                    try:
                        self.db.update_keyword_status(
                            keyword.get('id') if isinstance(keyword, dict) else None,
                            'covered',
                            article_id
                        )
                    except:
                        pass

                self.log("INFO", f"Article created: {article_data['title']} "
                               f"({article_data['word_count']} words)")

                return {
                    "status": "success",
                    "title": article_data['title'],
                    "word_count": article_data['word_count']
                }
            else:
                return {"status": "error", "message": "Article save failed"}

        except Exception as e:
            self.log("ERROR", f"Article creation failed: {str(e)}")
            return {"status": "error", "message": str(e)}

    def build_site(self) -> dict:
        """Build the static site and publish drafts."""
        self.log("INFO", "Building static site...")

        try:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from skills.site_builder.site_builder import build_all

            result = build_all()
            self.log("INFO", f"Site built: {result.get('articles_built', 0)} articles")

            # Auto-publish drafts after successful build
            publish_result = self.publish_drafts()

            return {
                "status": "success",
                "count": result.get('articles_built', 0),
                "published": publish_result.get('published', 0)
            }

        except Exception as e:
            self.log("ERROR", f"Site build failed: {str(e)}")
            return {"status": "error", "message": str(e)}

    def publish_drafts(self) -> dict:
        """Publish all draft articles."""
        try:
            import sqlite3
            from datetime import datetime

            db_path = Path(__file__).parent.parent / "data" / "db" / "agent.db"
            conn = sqlite3.connect(str(db_path))
            c = conn.cursor()

            c.execute("SELECT COUNT(*) FROM articles WHERE status='draft'")
            draft_count = c.fetchone()[0]

            if draft_count > 0:
                c.execute("""
                    UPDATE articles
                    SET status='published'
                    WHERE status='draft'
                """)
                published = c.rowcount
                conn.commit()
                self.log("INFO", f"Published {published} draft articles")
                conn.close()
                return {"published": published}

            conn.close()
            return {"published": 0}

        except Exception as e:
            self.log("WARNING", f"Publish drafts failed: {e}")
            return {"published": 0}

    def distribute_content(self, article_id: int = None) -> dict:
        """
        SEO-ONLY MODE: Social distribution disabled.
        This function is kept for compatibility but does nothing.
        Use internal linking and affiliate links instead.
        """
        self.log("INFO", "Social distribution disabled (SEO-ONLY mode)")
        return {"status": "skip", "message": "SEO-ONLY mode: social distribution disabled"}

    def submit_sitemap(self) -> dict:
        """Submit sitemap to Google (once per day max)."""
        try:
            import sqlite3

            db_path = Path(__file__).parent.parent / "data" / "db" / "agent.db"
            conn = sqlite3.connect(str(db_path))
            c = conn.cursor()

            # Vérifier si déjà soumis aujourd'hui
            c.execute("""
                SELECT MAX(submitted_at) as last_submitted
                FROM sitemap_submissions
                WHERE submitted_at >= date('now')
            """)

            row = c.fetchone()
            if row and row[0]:
                conn.close()
                self.log("INFO", "Sitemap already submitted today")
                return {"status": "skip", "message": "Already submitted today"}

            conn.close()

            # Soumettre
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from scripts.submit_to_google import submit_to_google as submit

            result = submit()

            if result.get("status") == "success":
                self.log("INFO", f"Sitemap verified: {result.get('sitemap_url')}")
            else:
                self.log("WARNING", f"Sitemap verification failed")

            return result

        except Exception as e:
            self.log("WARNING", f"Sitemap submission failed: {e}")
            return {"status": "error", "message": str(e)}

    def send_report(self, hours: int = None) -> dict:
        """Send Telegram report."""
        hours = hours or REPORT_INTERVAL_HOURS
        self.log("INFO", f"Sending Telegram report ({hours}h period)...")

        try:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from skills.telegram_reporter.report_to_telegram import (
                get_activity_summary, format_report, send_telegram_message
            )

            summary = get_activity_summary(hours)
            report = format_report(summary)
            result = send_telegram_message(report)

            if result['status'] == 'success':
                self.log("INFO", "Telegram report sent")
            else:
                self.log("WARNING", f"Telegram report failed: {result.get('message')}")

            return result

        except Exception as e:
            self.log("ERROR", f"Report failed: {str(e)}")
            return {"status": "error", "message": str(e)}

    def run_cycle(self) -> dict:
        """Run a complete agent cycle."""
        self.log("INFO", "=" * 50)
        self.log("INFO", "Starting agent cycle")

        run_id = self.db.create_agent_run("daily_cycle")

        results = {
            "keywords": 0,
            "articles": 0,
            "site_built": 0
        }

        try:
            # 1. Research keywords
            kw_result = self.research_keywords()
            if kw_result.get('status') == 'success':
                results["keywords"] = kw_result.get('saved', 0)

            # 2. Create article
            article_result = self.create_article()
            if article_result.get('status') == 'success':
                results["articles"] = 1
                article_title = article_result.get('title', 'Unknown')

            # 3. Build site
            build_result = self.build_site()
            if build_result.get('status') == 'success':
                results["site_built"] = build_result.get('count', 0)

            # 4. Submit sitemap to Google (once per day)
            self.submit_sitemap()

            # 5. SEO-ONLY: No social distribution
            # Social distribution disabled in v2.0 - focusing on SEO only
            self.log("INFO", "SEO-ONLY mode: skipping social distribution")

            # Complete the run
            summary = (f"Keywords: {results['keywords']}, "
                      f"Articles: {results['articles']}, "
                      f"Built: {results['site_built']}")

            self.db.complete_agent_run(run_id, summary)
            self.log("INFO", f"Cycle complete: {summary}")

            return {"status": "success", "results": results}

        except Exception as e:
            self.db.fail_agent_run(run_id, str(e))
            self.log("ERROR", f"Cycle failed: {str(e)}")
            return {"status": "error", "message": str(e)}

        finally:
            self.db.close()

    def run_continuous(self):
        """Run agent continuously with periodic checks."""
        self.log("INFO", f"Starting continuous mode (report every {REPORT_INTERVAL_HOURS}h)")

        last_report_time = time.time()

        while self.running:
            try:
                current_time = time.time()

                # Check if time for report
                if current_time - last_report_time >= REPORT_INTERVAL_HOURS * 3600:
                    self.send_report()
                    last_report_time = current_time

                # Also run a cycle periodically (daily)
                # In production, use proper scheduler like cron
                if current_time % 86400 < 300:  # Within first 5 minutes of day
                    self.run_cycle()

                # Sleep before next check
                time.sleep(60)

            except KeyboardInterrupt:
                self.log("INFO", "Agent stopped by user")
                break
            except Exception as e:
                self.log("ERROR", f"Error in continuous loop: {str(e)}")
                time.sleep(300)


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Hermes Affiliate SEO Agent")
    parser.add_argument("--once", action="store_true",
                       help="Run one cycle and exit")
    parser.add_argument("--continuous", action="store_true",
                       help="Run continuously")
    parser.add_argument("--report", action="store_true",
                       help="Send report only")
    parser.add_argument("--report-hours", type=int, default=None,
                       help="Report period in hours")

    args = parser.parse_args()

    agent = AgentOrchestrator()

    if args.report:
        agent.send_report(args.report_hours)
    elif args.once:
        agent.run_cycle()
    elif args.continuous:
        agent.run_continuous()
    else:
        # Default: run once
        agent.run_cycle()


if __name__ == "__main__":
    main()
