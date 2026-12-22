"""Đọc câu tìm kiếm: nhận ra nhóm linh kiện, ghép số với đơn vị và sửa lỗi gõ."""
import re
from collections import Counter
from difflib import get_close_matches

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from pipeline.normalization import fold
from .models import Component

GROUPS = (
    (("cooler",), r"bo tan nhiet|tan nhiet|tan(?= nuoc)|tan(?= khi)|cpu cooler|cooler(?! master)"),
    (("gpu",), r"card man hinh|card do hoa|card|vga|gpu"),
    (("mainboard",), r"bo mach chu|bo mach chinh|bo mach|mainboard|motherboard|main"),
    (("ssd",), r"o cung ssd|ssd"), (("hdd",), r"o cung hdd|hdd"), (("ssd","hdd"), r"o cung"),
    (("psu",), r"bo nguon may tinh|nguon may tinh|bo nguon|nguon|psu"),
    (("case",), r"vo may tinh|vo may|vo case|thung may|case"),
    (("monitor",), r"man hinh may tinh|man hinh|monitor"),
    (("ram",), r"bo nho ram|ram"), (("cpu",), r"bo vi xu ly|vi xu ly|cpu|chip"),
)
GROUP_WORDS = r"\b(?:" + "|".join(sorted("|".join(words for _,words in GROUPS).split("|"),key=len,reverse=True)) + r")\b"
FILLER = r"\b(?:gia re|gia tot|tot nhat|chinh hang|may tinh|cho|mua)\b"
SUFFIX = r"(\d) (?=(?:tb|gb|w|mm|inch|hz|mhz|ghz)\b)|(\d{3}[a-z]*) (?=(?:k|kf|ks|f|x|x3d|xt|xtx|gre|ti|super)\b)"
SEPARATOR = r"[ ./_-]?"
SAME = {**dict.fromkeys(("2k","qhd","1440p"),"(?:2k|qhd|1440p)"), **dict.fromkeys(("4k","uhd","2160p"),"(?:4k|uhd|2160p)")}
WATER = ("nước","aio","liquid")


def read_query(text: str, category: str | None = None) -> tuple[tuple[str, ...], list[str]]:
    """Trả nhóm linh kiện và các từ còn lại. 'card đồ họa rtx 4060 ti' cho ('gpu',) và ['rtx','4060ti']."""
    text = " ".join(fold(text).split())
    found = [(match.start(),-len(match[0]),groups) for groups,words in GROUPS if (match := re.search(r"\b(?:"+words+r")\b",text))]
    groups = min(found)[2] if found else ()
    if groups and category and category not in groups:
        groups = ()
    elif groups:
        text = re.sub(GROUP_WORDS," ",text)
    text = " ".join(re.sub(FILLER," ",text).split())
    while (joined := re.sub(SUFFIX,lambda match:match[1] or match[2],text)) != text:
        text = joined
    words = (word.strip("()[]{},;:|\"'“”.") for word in text.split())
    return groups, list(dict.fromkeys(word for word in words if re.search(r"\w",word)))[:12]


def pattern(word: str) -> str:
    """Biểu thức cho từ có chữ số. Chấp nhận dấu cách hoặc gạch nối giữa chữ và số, và 1 TB viết là 1000 GB."""
    if word in SAME:
        return r"(?<![a-z0-9])" + SAME[word]
    size = re.fullmatch(r"(\d+)(tb|gb)",word)
    if size:
        amount, unit = int(size[1]), size[2]
        tb = amount if unit=="tb" else next((amount//k for k in (1000,1024) if amount>=k and amount%k==0),None)
        if tb:
            return rf"(?<![0-9.])(?:{tb} ?tb?(?![a-z0-9])|{tb*1000} ?gb?|{tb*1024} ?gb?)"
        return rf"(?<![0-9.]){amount} ?gb?"
    word = re.sub(r"(?<=\d)(?:mm|inch)$","",word)
    return (r"(?<![0-9.])" if word[0].isdigit() else "") + SEPARATOR.join(re.findall(r"\d+|[a-z]+",word))


def matches(words: list[str]) -> list:
    """Mỗi từ phải có trong tên sản phẩm."""
    return [func.regexp_like(Component.name,pattern(word),"i") if re.search(r"\d",word)
            else or_(*(Component.name.icontains(name) for name in WATER)) if word=="nuoc"
            else Component.name.icontains(word,autoescape=True) for word in words]


def closest_first(text: str, words: list[str]) -> list:
    """Xếp theo số từ khớp trọn vẹn, để 'RTX 4060' đứng trước 'RTX 4060 Ti', rồi đến tên chứa đúng câu đã gõ."""
    numbered = [word for word in words if re.search(r"\d",word)]
    whole = [func.regexp_like(Component.name,pattern(word)+r"(?![a-z0-9])(?![ -]?(?:ti|super|xt|xtx|gre)(?![a-z]))","i") for word in numbered]
    return [sum(whole).desc(),Component.name.icontains(text.strip(),autoescape=True).desc()] if whole else []


def correct(session: Session, words: list[str]) -> list[str]:
    """Thay từ gõ sai bằng từ gần nhất trong tên sản phẩm. Không sửa từ có chữ số vì sẽ thành sản phẩm khác."""
    names = session.scalars(select(Component.name).where(Component.active.is_(True)))
    known = Counter(word for name in names for word in set(re.findall(r"[a-z]{4,}",fold(name))))
    common = [word for word,count in known.items() if count>=3]
    return [word if word in known or not re.fullmatch(r"[a-z]{4,}",word) else next(iter(get_close_matches(word,common,1,0.8)),word)
            for word in words]
