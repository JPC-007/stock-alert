from app.admin_alert import send_admin_alert
from app.bootstrap import build_market_client
from app.db import get_session
from app.job_audit import finish_job, start_job
from app.logging_util import get_logger
from app.services import weekly_bar_sync

logger = get_logger("run_weekly_bar_sync")

if __name__ == "__main__":
    with get_session() as session:
        job = start_job(session, "weekly_bar_sync")
        try:
            count = weekly_bar_sync.run(session, build_market_client(), limit_weeks=60)
            finish_job(session, job, "success", count)
            logger.info("weekly_bar_sync done, count=%s", count)
        except Exception as exc:
            finish_job(session, job, "failed", 0, str(exc))
            send_admin_alert(
                "A股服务任务失败",
                [
                    "任务: weekly_bar_sync",
                    f"错误: {str(exc)[:500]}",
                ],
            )
            logger.exception("weekly_bar_sync failed")
            raise
