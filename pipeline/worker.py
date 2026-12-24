"""Worker riêng điều phối batch và tác vụ huấn luyện."""
import logging
import os
import uuid
from datetime import datetime, timedelta
from threading import Lock

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import exists, select, text

from backend.app.database import MODE, SessionLocal, engine
from backend.app.models import PipelineRun, Retailer, Setting, TrainingRun
from ml.forecast import materialize
from ml.train import run_training
from pipeline.run_batch import queue, run_batch

log = logging.getLogger(__name__)
clock = BlockingScheduler()
mutex=Lock()


def scheduled() -> None:
    with SessionLocal() as db:
        if db.scalar(select(exists().where(PipelineRun.mode==MODE,PipelineRun.status.in_(["pending","running"])))):
            return
        if MODE=="live" and not db.scalar(select(exists().where(Retailer.enabled.is_(True)))):
            log.info("Chưa bật cửa hàng nào, bỏ qua lượt cập nhật giá theo lịch.")
            return
    queue("all",MODE)


def scheduled_training() -> None:
    with SessionLocal.begin() as db:
        if not db.scalar(select(exists().where(TrainingRun.status.in_(["pending","running"])))):
            db.add(TrainingRun(id=uuid.uuid4().hex,status="pending"))


def check_schedule() -> None:
    with SessionLocal() as db:
        setting=db.get(Setting,"pipeline")
        hours=float(setting.value["hour_interval"] if setting else os.getenv("PIPELINE_INTERVAL_HOURS","6"))
    job=clock.get_job("scheduled-ingestion")
    if job is None:
        clock.add_job(scheduled,"interval",hours=hours,id="scheduled-ingestion",max_instances=1)
    elif job.trigger.interval != timedelta(hours=hours):
        clock.reschedule_job(job.id,trigger=IntervalTrigger(hours=hours))


def work() -> None:
    if not mutex.acquire(blocking=False):
        return
    try:
        with SessionLocal() as db:
            run=db.scalar(select(PipelineRun).where(PipelineRun.status=="pending").order_by(PipelineRun.created_at).limit(1))
            training=db.scalar(select(TrainingRun).where(TrainingRun.status=="pending").order_by(TrainingRun.created_at).limit(1))
        if run:
            run_batch(run.source,run.mode,run.id)
            with SessionLocal() as db:
                if db.get(PipelineRun,run.id).status in {"success","partial"}:
                    materialize(db)
        elif training:
            run_training(training.id)
    except Exception:
        log.exception("Worker không xử lý được công việc.")
    finally:
        mutex.release()


def fail_unfinished(connection) -> None:
    """Đánh dấu lỗi các việc bị dừng giữa chừng. Batch đang chạy luôn giữ khóa, nên lấy được khóa nghĩa là batch đã dừng."""
    stopped=[select(TrainingRun).where(TrainingRun.status=="running",TrainingRun.updated_at<datetime.now()-timedelta(hours=2))]
    locked=connection.scalar(text("SELECT GET_LOCK('pc_insight_ai:batch', 5)"))
    if locked:
        stopped.append(select(PipelineRun).where(PipelineRun.status=="running"))
    try:
        with SessionLocal.begin() as db:
            for query in stopped:
                for row in db.scalars(query):
                    row.status="failed"
                    if isinstance(row,PipelineRun):
                        row.error="Worker trước dừng khi đang xử lý."
                        row.ended_at=datetime.now()
                    else:
                        row.message="Worker trước dừng khi đang xử lý."
    finally:
        if locked:
            connection.execute(text("SELECT RELEASE_LOCK('pc_insight_ai:batch')"))


def main() -> None:
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("apscheduler.executors.default").setLevel(logging.WARNING)
    with engine.connect() as lease:
        if not lease.scalar(text("SELECT GET_LOCK('pc_insight_ai:worker', 0)")):
            raise SystemExit("Đã có một worker đang chạy.")
        fail_unfinished(lease)
        check_schedule()
        clock.add_job(check_schedule,"interval",seconds=45,id="schedule-watch",max_instances=1)
        clock.add_job(work,"interval",seconds=3,id="process-queue",max_instances=1,coalesce=True)
        clock.add_job(scheduled_training,"interval",days=float(os.getenv("MODEL_RETRAIN_INTERVAL_DAYS","7")),
                      id="scheduled-training",max_instances=1,coalesce=True)
        log.info("Worker PC Insight AI đang chạy ở chế độ %s",MODE)
        try:
            clock.start()
        finally:
            lease.execute(text("SELECT RELEASE_LOCK('pc_insight_ai:worker')"))


if __name__=="__main__":
    main()
