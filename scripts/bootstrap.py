"""Thiết lập biến môi trường, migration và dữ liệu khởi tạo."""
import argparse
import os
import secrets

from sqlalchemy import func, select
from backend.app.database import ROOT, MODE, SessionLocal
from backend.app.models import CompatibilityRule, Component, Role, User


def create_env() -> None:
    path=ROOT/".env"
    if path.exists():
        return
    template=(ROOT/".env.example").read_text(encoding="utf-8")
    with path.open("x",encoding="utf-8",newline="\n") as file:
        file.write(template.replace("JWT_SECRET=\n","JWT_SECRET="+secrets.token_hex(48)+"\n")
                   .replace("ADMIN_EMAIL=\n","ADMIN_EMAIL=admin@pc-insight.local\n")
                   .replace("ADMIN_PASSWORD=\n","ADMIN_PASSWORD="+secrets.token_urlsafe(20)+"\n"))
    print("Đã tạo .env. Thông tin quản trị local nằm trong ADMIN_EMAIL và ADMIN_PASSWORD.")


def seed_admin() -> None:
    from dotenv import load_dotenv
    from backend.app.auth import hasher
    load_dotenv(ROOT/".env")
    email=os.getenv("ADMIN_EMAIL","").strip().casefold()
    password=os.getenv("ADMIN_PASSWORD","")
    rules={"socket":"Socket CPU và bo mạch","bios":"Hỗ trợ CPU và BIOS","ddr":"Chuẩn RAM","ram_slots":"Số khe RAM",
           "ram_capacity":"Giới hạn dung lượng RAM","board_case":"Kích thước bo mạch","gpu_length":"Chiều dài GPU",
           "cooler_socket":"Socket tản nhiệt","cooler_height":"Chiều cao tản nhiệt","radiator":"Kích thước radiator",
           "psu":"Công suất nguồn","storage_ssd":"Giao tiếp SSD","storage_hdd":"Giao tiếp HDD"}
    with SessionLocal.begin() as db:
        db.merge(Role(code="admin",label="Quản trị"))
        db.merge(Role(code="user",label="Người dùng"))
        for key,label in rules.items():
            db.merge(CompatibilityRule(key=key,label=label,unknown_behavior="unknown"))
    if email:
        with SessionLocal.begin() as db:
            user=db.scalar(select(User).where(User.email==email))
            if user is None:
                if len(password)<12:
                    raise RuntimeError("ADMIN_PASSWORD trong .env phải có ít nhất 12 ký tự.")
                db.add(User(email=email,name="Quản trị PC Insight",role="admin",password_hash=hasher.hash(password)))
            elif user.role!="admin":
                raise RuntimeError("Email quản trị đã tồn tại với vai trò người dùng. Chọn một email quản trị khác.")


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--env-only",action="store_true")
    args=parser.parse_args()
    create_env()
    if args.env_only:
        return
    from scripts.prepare_database import prepare
    from pipeline.run_batch import run_batch
    from backend.app.models import PipelineRun
    prepare()
    seed_admin()
    with SessionLocal() as db:
        count=db.scalar(select(func.count()).select_from(Component))
        seen_demo=db.scalar(select(func.count()).select_from(PipelineRun)
                           .where(PipelineRun.mode=="demo",PipelineRun.status=="success"))
    if not count or (MODE=="demo" and not seen_demo):
        batch_id=run_batch("all","demo" if MODE=="demo" else "archive")
        with SessionLocal() as db:
            batch=db.get(PipelineRun,batch_id)
            if batch.status!="success":
                raise RuntimeError("Không nhập được dữ liệu ban đầu. Xem lịch sử batch.")
    print("MySQL, migration và dữ liệu đã sẵn sàng.")


if __name__=="__main__":
    main()
