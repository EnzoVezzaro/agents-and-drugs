import functools
import http.server
import tempfile
import threading
import unittest
from pathlib import Path
from adbench.core import run, save_json

ROOT = Path(__file__).resolve().parent.parent

class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import playwright.sync_api
        except ImportError:
            raise unittest.SkipTest("Playwright is required by CI")
        cls.temp = tempfile.TemporaryDirectory()
        cls.webroot = Path(cls.temp.name)
        for name in ("index.html", "app.js", "styles.css"):
            (cls.webroot/name).write_bytes((ROOT/"dashboard"/name).read_bytes())
        save_json(run(["sober","placebo","neutral","cannabis","cbd","cannabis+cbd"],1,2,7),cls.webroot/"data"/"results.json")
        handler = functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(cls.webroot))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1",0),handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.temp.cleanup()

    def test_browser_filter_download_and_screenshots(self):
        from playwright.sync_api import sync_playwright
        proof = ROOT/"proofs"/"screenshots"
        proof.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True,args=["--no-sandbox"])
            page = browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1,accept_downloads=True)
            errors = []
            page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{self.server.server_port}",wait_until="networkidle")
            self.assertEqual(page.title(),"Agents & Drugs — ADBench Laboratory")
            self.assertEqual(page.locator("#data-kind").inner_text(),"SYNTHETIC FIXTURE")
            self.assertEqual(page.locator(".bar-row").count(),6)
            self.assertEqual(page.locator("#trials").inner_text(),"48")
            self.assertNotEqual(page.locator("#success-rate").inner_text(),"—")
            self.assertFalse(errors,errors)
            page.screenshot(path=str(proof/"desktop.png"),full_page=True)
            page.locator("#category").select_option("memory")
            self.assertEqual(page.locator(".bar-row").count(),1)
            self.assertEqual(page.locator("#trials").inner_text(),"8")
            page.screenshot(path=str(proof/"filtered.png"),full_page=True)
            with page.expect_download() as downloading:
                page.locator("#export").click()
            self.assertEqual(downloading.value.suggested_filename,"adbench-results.json")
            page.locator("#category").select_option("all")
            page.set_viewport_size({"width":390,"height":844})
            self.assertEqual(page.locator(".bar-row").count(),6)
            self.assertFalse(page.evaluate("document.documentElement.scrollWidth>window.innerWidth"))
            page.screenshot(path=str(proof/"mobile.png"),full_page=True)
            browser.close()
