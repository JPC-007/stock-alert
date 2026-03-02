from app.admin_alert import send_admin_alert
from app.bootstrap import build_market_client, build_sms_notifier
from app.db import get_session
from app.job_audit import finish_job, start_job
from app.logging_util import get_logger
from app.services import price_watch

logger = get_logger("run_price_watch")

if __name__ == "__main__":
    with get_session() as session:
        job = start_job(session, "price_watch")
        try:
            count = price_watch.run(session, build_market_client(), build_sms_notifier())
            finish_job(session, job, "success", count)
            logger.info("price_watch done, alerts=%s", count)
        except Exception as exc:
            finish_job(session, job, "failed", 0, str(exc))
            send_admin_alert(
                "A股服务任务失败",
                [
                    "任务: price_watch",
                    f"错误: {str(exc)[:500]}",
                ],
            )
            logger.exception("price_watch failed")
            raise
