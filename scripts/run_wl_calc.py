from app.admin_alert import send_admin_alert
from app.db import get_session
from app.job_audit import finish_job, start_job
from app.logging_util import get_logger
from app.services import wl_calc

logger = get_logger("run_wl_calc")

if __name__ == "__main__":
    with get_session() as session:
        job = start_job(session, "wl_calc")
        try:
            count = wl_calc.run(session)
            finish_job(session, job, "success", count)
            logger.info("wl_calc done, count=%s", count)
        except Exception as exc:
            finish_job(session, job, "failed", 0, str(exc))
            send_admin_alert(
                "A股服务任务失败",
                [
                    "任务: wl_calc",
                    f"错误: {str(exc)[:500]}",
                ],
            )
            logger.exception("wl_calc failed")
            raise
