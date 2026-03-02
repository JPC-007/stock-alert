from app.admin_alert import send_admin_alert
from app.bootstrap import build_sms_notifier
from app.db import get_session
from app.job_audit import finish_job, start_job
from app.logging_util import get_logger
from app.services import health_check

logger = get_logger("run_health_check")

if __name__ == "__main__":
    with get_session() as session:
        job = start_job(session, "health_check")
        try:
            count = health_check.run(session, build_sms_notifier())
            finish_job(session, job, "success", count)
            logger.info("health_check done, issues=%s", count)
        except Exception as exc:
            finish_job(session, job, "failed", 0, str(exc))
            send_admin_alert(
                "A股服务任务失败",
                [
                    "任务: health_check",
                    f"错误: {str(exc)[:500]}",
                ],
            )
            logger.exception("health_check failed")
            raise
