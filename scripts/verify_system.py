"""Kiểm tra dịch vụ local và các bộ phận chính của ứng dụng."""
from pathlib import Path
import httpx


def main():
    with httpx.Client(timeout=15) as client:
        site=client.get("http://127.0.0.1:5173/")
        site.raise_for_status()
        health=client.get("http://127.0.0.1:8000/health")
        health.raise_for_status()
        swagger=client.get("http://127.0.0.1:8000/docs")
        swagger.raise_for_status()
        statistics=client.get("http://127.0.0.1:8000/api/v1/analytics/summary")
        statistics.raise_for_status()
        print("Website và Swagger đã phản hồi HTTP 200.")
        print("MySQL:",health.json()["database"],"| Chế độ:",health.json()["mode"])
        result=statistics.json()
        print("Danh mục:",result["components"],"| Cửa hàng:",result["retailers"],"| Quan sát:",result["price_records"])
        if result["components"]==0:
            raise RuntimeError("Danh mục trống. Chạy setup.bat.")


if __name__=="__main__":
    main()
