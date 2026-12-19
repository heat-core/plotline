"""Optional QA: Python Playwright + a local Chromium browser. Uses synthetic data only."""
import argparse, os, tempfile, sys
from pathlib import Path
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from test_release import running, appcopy, request
from playwright.sync_api import sync_playwright, expect

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser", help="Path to compatible Chromium executable")
    parser.add_argument("--screens", type=Path, help="Output folder for optional synthetic screenshots")
    args=parser.parse_args()
    if args.screens: args.screens.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        work=Path(tmp)
        with running(appcopy(work/"app"),work/"data",cli=True) as url:
            request(url,"/api/user/profile",{"name":"Demo A","avatar":"👤"})
            request(url,"/api/profiles/add",{"name":"Demo B","avatar":"🌙"})
            browser=p.chromium.launch(executable_path=args.browser, headless=True)
            print("Browser:",browser.version)
            ctx=browser.new_context(viewport={"width":1280,"height":800}, service_workers="block")
            page=ctx.new_page()
            errors=[]; external=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            def local_only(route):
                if urlparse(route.request.url).hostname in ("127.0.0.1","localhost"):
                    route.continue_()
                else:
                    external.append(route.request.url); route.abort()
            ctx.route("**/*",local_only)
            page.goto(url)
            page.locator("#tab-btn-movies").click()
            page.get_by_role("button",name="+ Add a movie").click()
            page.locator("#add-m-title").fill("Windowlight & Rain (demo)")
            page.locator("#add-m-year").fill("2025")
            page.locator("#add-m-runtime").fill("95")
            page.locator("#add-m-status").select_option("Watched")
            page.get_by_role("button",name="Add Custom Movie").click()
            expect(page.locator("#mb-hours")).to_have_text("1"); expect(page.locator("#mb-mins")).to_have_text("35")
            expect(page.locator("#movies-grid .card-title")).to_have_text("Windowlight & Rain (demo)")
            if args.screens: page.screenshot(path=str(args.screens/"01-first-watch.png"))
            page.locator("#movies-grid button").filter(has_text="Rewatch").click()
            expect(page.locator("#mb-hours")).to_have_text("3"); expect(page.locator("#mb-mins")).to_have_text("10")
            if args.screens: page.screenshot(path=str(args.screens/"02-rewatch.png"))
            page.locator("#nav-profile-btn").click()
            page.locator("#profile-dropdown-list button").filter(has_text="Demo B").click()
            expect(page.locator("#mb-watched")).to_have_text("0")
            expect(page.locator("#mb-hours")).to_have_text("0")
            expect(page.locator("#nav-profile-name")).to_have_text("Demo B")
            if args.screens: page.screenshot(path=str(args.screens/"03-second-profile.png"))
            page.set_viewport_size({"width":390,"height":844}); page.locator("#lang-toggle-btn").click()
            expect(page.locator("html")).to_have_attribute("dir","rtl")
            page.reload(); page.locator("#tab-btn-movies").click()
            expect(page.locator("#mb-hours")).to_have_text("۰")
            expect(page.locator("html")).to_have_attribute("lang","fa")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "horizontal page overflow"
            if args.screens: page.screenshot(path=str(args.screens/"04-mobile-fa.png"))
            assert not errors, errors
            assert not external, external
            print("PASS: synthetic 95→190 min, independent profile 0, FA mobile 390px, offline-internet reload, no page errors/external requests.")
            browser.close()
if __name__=="__main__": main()
