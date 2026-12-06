
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import text

from app.database import SessionLocal

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(timezone="UTC")


def generate_previous_hour_summary():
    """
    Generate occupancy summaries for the previous completed hour.
    """

    now = datetime.now(timezone.utc)

    # Get the beginning of the previous completed hour.
    previous_hour = (
        now.replace(minute=0, second=0, microsecond=0)
        - timedelta(hours=1)
    )

    db = SessionLocal()

    try:
        db.execute(
            text("""
                CALL generate_hourly_occupancy_summary(
                    :hour_start
                )
            """),
            {"hour_start": previous_hour}
        )

        db.commit()

        logger.info(
            "Hourly occupancy summary generated for %s",
            previous_hour
        )

    except Exception:
        db.rollback()
        logger.exception(
            "Failed to generate hourly occupancy summary"
        )

    finally:
        db.close()


def start_scheduler():
    if scheduler.running:
        return

    scheduler.add_job(
        generate_previous_hour_summary,
        trigger="cron",
        minute=5,
        id="hourly_occupancy_summary",
        replace_existing=True,
        max_instances=1,
        coalesce=True
    )

    scheduler.start()

    logger.info("Hourly occupancy scheduler started")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Hourly occupancy scheduler stopped")

def get_scheduler_status():
    return {
        "running": scheduler.running,
        "jobs": [
            {
                "id": job.id,
                "next_run_time": str(job.next_run_time)
            }
            for job in scheduler.get_jobs()
        ]
    }
