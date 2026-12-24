"""Các phép đo gợi ý cấu hình dùng trong báo cáo. Chạy từ thư mục dự án, MySQL đang bật, không cần mở website.

Website giới hạn mỗi lần giải 1,5 giây. Khi chạy nhiều tiến trình, máy chậm hơn, nên các phép đo dùng FULL_SOLVE
để mọi lần giải đều tới kết quả tối ưu và lần chạy nào cũng cho số giống nhau.
"""
import json

from backend.app.database import ROOT

FULL_SOLVE = 30
MAIN_BUDGETS = (15,20,30,40,60)
MAIN_USES = ("Văn phòng","Gaming eSports","Gaming AAA","AI và Machine Learning")
CASES = [(budget,use) for budget in MAIN_BUDGETS for use in MAIN_USES]


def save(name: str, data: dict, hide: str = "") -> None:
    text = json.dumps(data,ensure_ascii=False,indent=1)
    (ROOT/"reports"/"evaluation"/f"{name}.json").write_text(text+"\n",encoding="utf-8")
    print(json.dumps({key:value for key,value in data.items() if key!=hide},ensure_ascii=False,indent=1))
