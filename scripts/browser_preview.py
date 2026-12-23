"""Focused visible Chrome regression for superseded page requests. No external fixtures."""

import io
from urllib.parse import parse_qs, urlsplit

from PIL import Image
from playwright.sync_api import expect
from pypdf import PdfWriter

from scripts.browser_phase2b import api, run, web


def smoke(browser, settings):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(9000)
    errors, cancelled, superseded = [], [], set()

    def failed(r):
        if (
            r in superseded
            and r.failure == "net::ERR_ABORTED"
            and r.resource_type == "image"
            and "/preview?" in r.url
        ):
            cancelled.append(r)
        else:
            errors.append((r.failure, r.resource_type))

    page.on("requestfailed", failed)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: errors.append(r.status) if r.status >= 400 else None)
    root = api + "/api/v1/cases"
    c = page.request.post(root, data={"title": "Fictional navigation check"})
    assert c.ok
    cid = c.json()["id"]
    path = root + "/" + cid + "/documents"

    def upload(color=None, suffix=""):
        data = io.BytesIO()
        if color:
            Image.new("RGB", (320, 240), color).save(data, "PNG")
        else:
            pdf = PdfWriter()
            pdf.add_blank_page(400, 300)
            pdf.add_blank_page(300, 400)
            pdf.write(data)
        r = page.request.post(
            path + suffix,
            multipart={
                "file": {
                    "name": color + ".png" if color else "survey.pdf",
                    "mimeType": "image/png" if color else "application/pdf",
                    "buffer": data.getvalue(),
                }
            },
        )
        assert r.ok, r.status
        return r.json()

    png = upload("blue")
    book = upload()
    updated = upload("green", "/" + png["id"] + "/versions")
    page.goto(web + "/cases/" + cid + "/review?doc=" + png["id"], wait_until="networkidle")

    def btn(name):
        return page.get_by_role("button", name=name, exact=True)

    def check(doc, n=1, side="Left"):
        image = page.get_by_alt_text(side + " page " + str(n), exact=True)
        expect(image).to_be_visible()
        v = doc["latest_version"]
        url = urlsplit(image.get_attribute("src"))
        assert url.path.endswith("/" + doc["id"] + "/preview")
        args = parse_qs(url.query)
        assert args["version_number"] == [str(v["version_number"])] and args["page"] == [str(n)]
        assert image.evaluate("i=>i.complete && i.naturalWidth>0 && i.currentSrc===i.src")
        expect(page.get_by_label(side + " version", exact=True)).to_have_value(v["id"])
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    check(updated)
    btn("Next document").click()
    check(book)
    btn("Next page").click()
    check(book, 2)
    btn("Previous page").click()
    check(book)
    btn("Previous document").click()
    check(updated)
    page.get_by_label("Left version").select_option(png["latest_version"]["id"])
    check(png)
    page.get_by_label("Left version").select_option(updated["latest_version"]["id"])
    check(updated)
    btn("Compare").click()
    check(book, 1, "Right")
    btn("Swap").click()
    check(book)
    check(updated, 1, "Right")
    btn("Single view").click()
    check(book)
    page.wait_for_load_state("networkidle")

    # Give each requested page time to start, then deliberately replace its DOM node.
    dev = page.context.new_cdp_session(page)
    dev.send("Network.enable")
    dev.send("Network.setCacheDisabled", {"cacheDisabled": True})

    def fresh_reader():
        page.goto(web + "/cases/" + cid + "/review?doc=" + book["id"], wait_until="networkidle")
        check(book)

    dev.send(
        "Network.emulateNetworkConditions",
        {"offline": False, "latency": 650, "downloadThroughput": -1, "uploadThroughput": -1},
    )
    for w, h in [(1440, 900), (390, 844)]:
        page.set_viewport_size({"width": w, "height": h})
        fresh_reader()
        with page.expect_request(
            lambda r: "/preview?" in r.url and "page=2" in r.url and "thumbnail" not in r.url
        ) as old:
            btn("Next page").click()
        superseded.add(old.value)
        btn("Next document").click()
        check(updated)
        btn("Previous document").click()
        check(book)
        page.wait_for_load_state("networkidle")
        check(book)
        print("Rapid previous/next and page replacement PASS", w, h, flush=True)
    fresh_reader()
    with page.expect_request(
        lambda r: "/preview?" in r.url and "page=2" in r.url and "thumbnail" not in r.url
    ) as old:
        btn("Next page").click()
    superseded.add(old.value)
    page.locator("main a[href^='/documents']").first.click()
    expect(page.get_by_role("heading", name="Document Library")).to_be_visible()
    page.wait_for_load_state("networkidle")
    expect(page.locator(".evidence-pane")).to_have_count(0)
    print(
        "Preview requests deliberately superseded",
        len(superseded),
        "cancelled by Chrome",
        len(cancelled),
        "unexpected errors",
        errors,
        flush=True,
    )
    assert not errors
    print("Preview smoke PASS")


if __name__ == "__main__":
    run(smoke)
