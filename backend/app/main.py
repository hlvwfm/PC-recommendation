"""Điểm vào FastAPI của PC Insight AI."""
import logging
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from . import admin, auth, features, market, user_data
from .auth import Db
from .database import MODE
from ai_assistant.service import router as chat_router

app=FastAPI(title="PC Insight AI",version="0.1.0",description="Theo dõi giá linh kiện, xây dựng và kiểm tra cấu hình PC.")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
                   allow_methods=["GET","POST","PUT","PATCH","DELETE"],allow_headers=["Authorization","Content-Type"])
for router in (market.router,auth.router,user_data.router,admin.router,chat_router,features.router):
    app.include_router(router,prefix="/api/v1")
log=logging.getLogger("pc_insight")
buckets=defaultdict(deque)
bucket_lock=Lock()


@app.middleware("http")
async def limit_and_headers(request:Request,call_next):
    path=request.url.path
    if path.startswith("/api/v1/"):
        limit=12 if path.startswith(("/api/v1/auth/login","/api/v1/auth/register","/api/v1/chat/")) and request.method=="POST" else 240
        key=(request.client.host if request.client else "unknown",limit)
        timestamp=time.monotonic()
        with bucket_lock:
            if len(buckets)>1000:
                for old in [k for k,v in buckets.items() if v and v[-1]<timestamp-60]:
                    del buckets[old]
            bucket=buckets[key]
            while bucket and bucket[0]<timestamp-60:
                bucket.popleft()
            if len(bucket)>=limit:
                return JSONResponse({"detail":"Bạn thao tác quá nhanh. Hãy thử lại sau một phút."},429,headers={"Retry-After":"60"})
            bucket.append(timestamp)
    response=await call_next(request)
    response.headers.update({"X-Content-Type-Options":"nosniff","Referrer-Policy":"strict-origin-when-cross-origin","X-Frame-Options":"DENY"})
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request:Request,exc:RequestValidationError):
    return JSONResponse({"detail":"Thông tin gửi lên chưa hợp lệ.",
                         "fields":[{"field":".".join(map(str,e["loc"])),"code":e["type"]} for e in exc.errors()]},422)


@app.exception_handler(SQLAlchemyError)
async def database_error(request:Request,exc:SQLAlchemyError):
    log.error("Lỗi MySQL khi xử lý %s (%s)",request.url.path,type(exc).__name__)
    return JSONResponse({"detail":"Tạm thời không truy cập được dữ liệu."},503)


@app.get("/health",tags=["Hệ thống"])
@app.get("/api/v1/health",tags=["Hệ thống"])
def health(db:Db) -> dict:
    db.execute(text("SELECT 1"))
    return {"status":"ok","database":"mysql","mode":MODE}
