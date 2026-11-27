"""Lesson 6: Playwright basics on https://the-internet.herokuapp.com (a practice site).

Each part shows one idea. Run it and watch the browser:
  1. open a page, read text, take a screenshot
  2. fill a login form and check the result
  3. checkboxes and dropdowns
  4. auto-wait: Playwright waits for things to appear
  5. JavaScript alerts
  6. upload a file (no file dialog)
  7. read a table

Run:  python lessons/06_playwright_basics.py
"""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

SITE = "https://the-internet.herokuapp.com"
OUT = Path(__file__).resolve().parents[1] / "output"
OUT.mkdir(exist_ok=True)

with sync_playwright() as p:
    # headless=False shows the window. slow_mo slows each action so the class can follow.
    browser = p.chromium.launch(headless=False, slow_mo=500)
    page = browser.new_page()

    # 1. Open a page, read text, take a screenshot
    page.goto(SITE)
    print("1. Title:", page.title())
    print("   Heading:", page.locator("h1").inner_text())
    page.screenshot(path=str(OUT / "basics_home.png"))

    # 2. Login form. Find fields by their label, the way a person reads them.
    page.goto(f"{SITE}/login")
    page.get_by_label("Username").fill("tomsmith")
    page.get_by_label("Password").fill("SuperSecretPassword!")
    page.get_by_role("button", name="Login").click()
    expect(page.locator("#flash")).to_contain_text("You logged into a secure area!")
    print("2. Logged in. Now at:", page.url)

    # 3. Checkboxes and dropdown
    page.goto(f"{SITE}/checkboxes")
    boxes = page.locator("input[type=checkbox]")
    boxes.nth(0).check()
    boxes.nth(1).uncheck()
    print("3. Checkboxes:", [boxes.nth(i).is_checked() for i in range(boxes.count())])
    page.goto(f"{SITE}/dropdown")
    page.locator("#dropdown").select_option("Option 2")
    print("   Dropdown:", page.locator("#dropdown option:checked").inner_text())

    # 4. Auto-wait. The text shows up about 5 seconds after Start. No sleep needed.
    page.goto(f"{SITE}/dynamic_loading/1")
    page.get_by_role("button", name="Start").click()
    expect(page.locator("#finish")).to_have_text("Hello World!", timeout=10000)
    print("4. Waited for:", page.locator("#finish").inner_text().strip())

    # 5. JavaScript alerts. Say what to do with the dialog before it opens.
    page.goto(f"{SITE}/javascript_alerts")
    page.on("dialog", lambda dialog: dialog.accept(prompt_text="Asha"))
    page.get_by_role("button", name="Click for JS Prompt").click()
    print("5. Alert result:", page.locator("#result").inner_text())

    # 6. Upload a file. set_input_files fills the file input directly.
    page.goto(f"{SITE}/upload")
    page.locator("#file-upload").set_input_files(str(OUT / "basics_home.png"))
    page.locator("#file-submit").click()
    print("6. Uploaded:", page.locator("#uploaded-files").inner_text())

    # 7. Read a table into Python
    page.goto(f"{SITE}/tables")
    rows = page.locator("#table1 tbody tr")
    for i in range(rows.count()):
        cells = rows.nth(i).locator("td").all_inner_texts()
        print(f"7. {cells[0]} {cells[1]}: {cells[3]}")

    browser.close()
