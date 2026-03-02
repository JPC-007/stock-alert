from app.admin_alert import send_admin_alert
from app.bootstrap import build_sms_notifier
from app.db import get_session
from app.job_audit import finish_job, start_job
from app.logging_util import get_logger
from app.services import full_validate

logger = get_logger("run_full_validate")

if __name__ == "__main__":
    with get_session() as session:
        job = start_job(session, "full_validate")
        try:
            count = full_validate.run(session, build_sms_notifier())
            finish_job(session, job, "success", count)
            logger.info("full_validate done, issues=%s", count)
        except Exception as exc:
            finish_job(session, job, "failed", 0, str(exc))
            send_admin_alert(
                "A股服务任务失败",
                [
                    "任务: full_validate",
                    f"错误: {str(exc)[:500]}",
                ],
            )
            logger.exception("full_validate failed")
            raise
