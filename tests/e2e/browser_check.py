"""Kiểm thử trình duyệt desktop và thiết bị nhỏ với website local đang chạy."""
import os
import re
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

URL=os.getenv("PC_INSIGHT_UI","http://127.0.0.1:5173")
ROOT=Path(__file__).resolve().parents[2]


def check_catalog(page: Page, report: Path) -> None:
    page.goto(URL + "/linh-kien", wait_until="domcontentloaded")
    expect(page.get_by_role("heading", name="Danh mục linh kiện")).to_be_visible()
    expect(page.locator(".catalog-card-facts").first).to_be_visible()
    page.screenshot(path=report / "website-catalog.png", animations="disabled")

    categories = page.get_by_role("navigation", name="Danh mục linh kiện")
    categories.get_by_role("link", name="Bo mạch chủ").click()
    filters = page.locator("#catalog-filters")
    filters.get_by_label("Socket", exact=True).select_option("LGA1700")
    expect(page.get_by_role("button", name="Bỏ lọc LGA1700")).to_be_visible()
    min_price = filters.get_by_label("Giá từ (₫)", exact=True)
    max_price = filters.get_by_label("Giá đến (₫)", exact=True)
    min_price.fill("5000000")
    max_price.fill("3000000")
    apply_price = filters.get_by_role("button", name="Áp dụng khoảng giá")
    apply_price.click()
    expect(filters.get_by_role("alert")).to_contain_text("Giá tối đa")
    min_price.fill("2000000")
    apply_price.click()
    expect(page.get_by_role("button", name="Bỏ lọc Từ 2.000.000 ₫")).to_be_visible()
    for label in ("Bỏ lọc Từ 2.000.000 ₫", "Bỏ lọc Đến 3.000.000 ₫"):
        page.get_by_role("button", name=label).click()

    catalog_search = page.get_by_role("search").get_by_role("textbox", name="Tìm linh kiện")
    catalog_search.fill("H610M H V2 DDR4")
    expect(page).to_have_url(re.compile(r"[?&]q=H610M\+H\+V2\+DDR4(?:&|$)"))
    page.get_by_role("button", name="Dạng danh sách").click()
    card = page.locator(".catalog-grid.is-list").get_by_role("article").first
    expect(card.get_by_role("heading")).to_contain_text(re.compile(r"H610M[- ]H V2"))
    compare = card.get_by_role("button", name="So sánh", exact=False)
    compare.click()
    expect(compare).to_have_attribute("aria-pressed", "true")
    compare.click()
    expect(compare).to_have_attribute("aria-pressed", "false")
    card.get_by_role("link").click()
    page.reload(wait_until="domcontentloaded")
    expect(page.locator(".product-market-summary")).to_be_visible()
    page.screenshot(path=report / "website-product-detail.png", animations="disabled")
    page.get_by_role("navigation", name="Nội dung chi tiết").get_by_role("link", name="Thông số kỹ thuật").click()
    expect(page).to_have_url(re.compile(r"#thong-so$"))


def check_mobile_catalog(phone: Page, report: Path) -> None:
    phone.goto(URL + "/linh-kien?category=gpu", wait_until="domcontentloaded")
    expect(phone.locator(".catalog-card").first.get_by_role("heading")).to_be_visible()
    phone.screenshot(path=report / "website-catalog-mobile.png", animations="disabled")
    filters = phone.locator("#catalog-filters")
    toggle = phone.locator(".catalog-filter-toggle")
    expect(filters).to_be_hidden()
    toggle.click()
    expect(filters.get_by_label("VRAM tối thiểu")).to_be_visible()
    assert filters.locator(".catalog-range").evaluate("""range => [...range.querySelectorAll('input')].every(
        input => input.getBoundingClientRect().right <= range.getBoundingClientRect().right + 1
    )"""), "Ô nhập giá tràn ra ngoài bộ lọc."
    filters.get_by_label("VRAM tối thiểu").select_option("12")
    expect(phone.get_by_role("button", name="Bỏ lọc Từ 12 GB")).to_be_attached()
    toggle.click()
    phone.get_by_role("button", name="Dạng danh sách").click()
    expect(phone.locator(".catalog-grid.is-list").get_by_role("article").first).to_be_visible()
    assert phone.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Danh mục bị tràn chiều ngang."


def check_empty_budget(page: Page) -> None:
    """Cấu hình không đặt ngân sách phải giữ nguyên. API cấu hình được giả lập để không ghi vào cơ sở dữ liệu."""
    part = page.request.get(URL + "/api/v1/components?category=ssd").json()["items"][0]["id"]
    build = {"id": 1, "name": "PC không ngân sách", "budget": None, "share_code": "thu", "created_at": "2026-12-25T00:00:00",
             "items": [{"component_id": part, "quantity": 1, "owned": False, "offer_id": None}]}
    page.route("**/api/v1/builds/shared/thu", lambda route: route.fulfill(json=build))
    page.route("**/api/v1/builds", lambda route: route.fulfill(json=[build]))
    page.route(re.compile(r"/api/v1/(watchlists|alerts|notifications)$"), lambda route: route.fulfill(json=[]))
    use_budget = lambda value: page.evaluate("value => localStorage.setItem('pcinsight-budget', value)", value)
    budget = page.get_by_label("Ngân sách (₫)", exact=True)

    page.goto(URL + "/pc-builder", wait_until="domcontentloaded")
    budget.fill("")
    page.reload(wait_until="domcontentloaded")
    expect(budget).to_have_value("")

    use_budget("1000")
    page.goto(URL + "/cau-hinh/thu", wait_until="domcontentloaded")
    expect(page.get_by_text("Tổng giá", exact=True)).to_be_visible()
    expect(page.get_by_text("Không đặt ngân sách")).to_be_visible()
    expect(page.get_by_text(re.compile("^Vượt "))).to_have_count(0)
    page.get_by_role("button", name="Sao chép vào Builder").click()
    expect(budget).to_have_value("")

    use_budget("1000")
    page.evaluate("""() => localStorage.setItem('pcinsight-session', JSON.stringify(
        {access_token: 'x', refresh_token: 'x', user: {id: 1, name: 'Thử', email: 'thu@example.com', role: 'user'}}))""")
    page.goto(URL + "/tai-khoan", wait_until="domcontentloaded")
    page.get_by_role("button", name="Mở trong Builder").click()
    expect(budget).to_have_value("")


def run() -> None:
    report=ROOT/"reports"/"evaluation"
    report.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as playwright:
        try:
            browser=playwright.chromium.launch(headless=True)
        except Exception:
            browser=playwright.chromium.launch(headless=True,channel="msedge")
        page=browser.new_page(viewport={"width":1440,"height":1000},reduced_motion="reduce")
        uncaught=[]
        page.on("pageerror",lambda error:uncaught.append(str(error)))
        page.goto(URL,wait_until="domcontentloaded")
        expect(page.locator("#home-title")).to_contain_text("Hiểu giá.")
        expect(page.get_by_text("Linh kiện trong danh mục")).to_be_visible(timeout=12000)
        expect(page.get_by_role("heading",name="Xu hướng giá")).to_be_attached()
        if not page.get_by_alt_text("Ảnh cận cảnh bộ vi xử lý trên bo mạch đen").evaluate("(img)=>img.complete && img.naturalWidth>0"):
            raise AssertionError("Ảnh hero chưa tải được.")
        expect(page.get_by_role("img",name="Giá danh mục trung bình theo thời gian")).to_be_attached()
        page.screenshot(path=report/"website-desktop.png",full_page=True,animations="disabled")
        page.get_by_role("button",name="7 ngày",exact=True).click()
        expect(page.get_by_role("button",name="7 ngày",exact=True)).to_have_attribute("aria-pressed","true")
        page.get_by_label("Nhóm linh kiện trên biểu đồ").select_option("gpu")
        expect(page.get_by_role("img",name="Giá danh mục trung bình theo thời gian")).to_be_attached()
        page.keyboard.press("Control+k")
        quick=page.get_by_role("dialog",name="Tìm linh kiện")
        expect(quick.get_by_role("textbox")).to_be_focused()
        quick.get_by_role("textbox").fill("Mainboard Gigabyte H610M H V2 DDR4")
        expect(quick.locator(".suggestions").get_by_role("link").first).to_be_visible()
        page.keyboard.press("Escape")
        expect(quick).not_to_be_visible()
        search=page.get_by_role("textbox",name="Tìm kiếm trên thị trường")
        search.fill("Mainboard Gigabyte H610M H V2 DDR4")
        expect(page.locator(".suggestions").get_by_text("Mainboard Gigabyte H610M H V2 DDR4",exact=False)).to_be_visible()
        page.locator(".suggestions").get_by_role("link").first.click()
        expect(page.get_by_role("heading",name="Mainboard Gigabyte H610M H V2 DDR4")).to_be_visible()
        expect(page.get_by_text("LGA1700",exact=True)).to_be_visible()
        page.get_by_role("button",name="Thêm vào cấu hình").click()
        page.evaluate("window.scrollTo(0,0)")
        page.get_by_role("navigation",name="Điều hướng chính").get_by_text("PC Builder").click()
        expect(page.get_by_role("heading",name="Tóm tắt cấu hình")).to_be_visible()
        slot=page.locator(".slot").filter(has=page.get_by_text("Bộ vi xử lý",exact=True))
        slot.get_by_role("button",name="Thêm linh kiện").click()
        slot.get_by_role("textbox",name="Tìm linh kiện").fill("225 LGA1851")
        choice=slot.get_by_role("button",name="CPU Intel Core Ultra 5 225 (",exact=False).first
        expect(choice).to_be_visible()
        choice.click()
        expect(page.get_by_role("progressbar",name="Tiến độ chọn linh kiện")).to_have_attribute("aria-valuenow","2")
        expect(page.get_by_text("Socket CPU LGA1851 khác socket bo mạch chủ LGA1700.")).to_be_visible()
        expect(page.get_by_text("Chưa chọn RAM, GPU",exact=False)).to_be_visible()
        page.screenshot(path=report/"website-builder.png",full_page=True,animations="disabled")
        page.get_by_role("link",name="Gợi ý theo ngân sách").click()
        expect(page.get_by_role("heading",name="Gợi ý cấu hình thông minh")).to_be_visible()
        page.get_by_role("button",name="Tiếp tục").click()
        page.get_by_label("Ngân sách (₫)").fill("20000000")
        page.get_by_role("button",name="Tiếp tục").click()
        page.get_by_role("button",name="Tạo cấu hình").click()
        expect(page.get_by_text("Ưu tiên hiệu năng",exact=True)).to_be_visible(timeout=25000)
        page.get_by_role("link",name="Trợ lý AI").click()
        expect(page.get_by_role("heading",name="PC Insight Assistant")).to_be_visible()
        if page.request.get(URL + "/api/v1/chat/status").json()["configured"]:
            expect(page.get_by_text("Đăng nhập để trò chuyện với trợ lý.")).to_be_visible()
        else:
            expect(page.get_by_role("heading",name="Trợ lý AI chưa được cấu hình")).to_be_visible()
        check_catalog(page, report)
        check_empty_budget(browser.new_page())
        if uncaught:
            raise AssertionError(uncaught)
        phone=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,reduced_motion="reduce")
        phone.goto(URL,wait_until="domcontentloaded")
        expect(phone.get_by_text("Nhà bán lẻ có giá")).to_be_visible()
        phone.get_by_role("button",name="Mở menu").click()
        expect(phone.get_by_role("navigation",name="Điều hướng chính").get_by_text("Theo dõi giá")).to_be_visible()
        phone.get_by_role("button",name="Đóng menu").click()
        overflow=phone.evaluate("document.documentElement.scrollWidth>window.innerWidth")
        if overflow:
            raise AssertionError("Trang chủ bị tràn ngang ở kích thước 390px.")
        phone.screenshot(path=report/"website-mobile.png",full_page=True,animations="disabled")
        check_mobile_catalog(phone, report)
        browser.close()
    print("PASS: desktop/mobile, danh mục và bộ lọc, tìm kiếm, thông số, PC Builder, gợi ý ngân sách và trạng thái AI.")


if __name__=="__main__":
    run()
