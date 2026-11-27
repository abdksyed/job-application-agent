"""Lesson 7: Playwright fills a job form.

A script that knows the form. Every company on Ashby uses the same form,
so this one script works for all of them.

  1. open the job form in a visible browser
  2. fill the fields by their label
  3. upload the resume
  4. take a screenshot
  5. click Submit only if you pass --submit (or SUBMIT_FORMS = True in config.py)

Run:  python lessons/07_playwright_form.py <ashby application url> [--submit]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from playwright.sync_api import sync_playwright

from job_agent import config
from job_agent.browser_apply import resume_for_upload

args = [a for a in sys.argv[1:] if a != "--submit"]
submit = config.SUBMIT_FORMS or "--submit" in sys.argv
url = args[0] if args else "https://jobs.ashbyhq.com/composio/a4046674-59ee-41fd-9045-2a7058a467e1/application"
me = config.APPLICANT
screenshot = config.OUTPUT_DIR / "playwright_form.png"
config.OUTPUT_DIR.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()
    page.goto(url)

    # Fill by label: the same words a person reads on the form.
    page.get_by_label("Name", exact=True).fill(me["name"])
    page.get_by_label("Email", exact=True).fill(me["email"])
    phone = page.get_by_label("Phone", exact=False)
    if phone.count() == 1:  # not every company asks for a phone number
        phone.fill(me["phone"])

    # Upload the resume. No file dialog opens.
    page.locator("#_systemfield_resume").set_input_files(str(resume_for_upload()))
    page.wait_for_timeout(3000)  # Ashby reads the resume after upload

    page.screenshot(path=str(screenshot), full_page=True)
    print("Filled. Screenshot:", screenshot)

    if submit:
        page.get_by_role("button", name="Submit Application").click()
        page.wait_for_timeout(8000)
        page.screenshot(path=str(config.OUTPUT_DIR / "playwright_after_submit.png"))
        if "thank" in page.locator("body").inner_text().lower():
            print("Applied.")
        else:
            # Usually a captcha. A fresh automated browser looks like a bot. See lesson 9.
            print("No confirmation. Probably a captcha. See output/playwright_after_submit.png")
    else:
        print("Not submitting. Pass --submit to apply.")
        page.wait_for_timeout(5000)

    browser.close()
