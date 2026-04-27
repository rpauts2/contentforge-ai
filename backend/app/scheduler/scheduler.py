from __future__ import annotations

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger

from app.scheduler import jobs

scheduler = BackgroundScheduler(timezone="UTC")


def start_scheduler() -> None:
    if scheduler.running:
        return
    # см. ТЗ → таблица «Задачи»
    scheduler.add_job(jobs.scrape_news_job, IntervalTrigger(hours=6), id="news_scrape", replace_existing=True)
    scheduler.add_job(jobs.generate_articles_job, CronTrigger(hour="9,15"), id="articles_gen", replace_existing=True)
    scheduler.add_job(jobs.generate_products_job, CronTrigger(hour="11"), id="products_gen", replace_existing=True)
    scheduler.add_job(jobs.publish_pending_job, IntervalTrigger(hours=1), id="publish", replace_existing=True)
    scheduler.add_job(jobs.update_analytics_job, IntervalTrigger(hours=12), id="analytics", replace_existing=True)
    scheduler.add_job(jobs.optimize_prices_job, CronTrigger(hour="3"), id="prices", replace_existing=True)
    scheduler.start()
    logger.info("scheduler started with {} jobs", len(scheduler.get_jobs()))


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("scheduler stopped")
