---
name: linkedin-easy-apply
description: How to apply to a LinkedIn Easy Apply job in ego-browser. Read it together with the ego-browser skill.
---

# LinkedIn Easy Apply

The Easy Apply dialog is inside a shadow DOM. `document.querySelector` does not see it.
These patterns work.

## Read the dialog
`await page.snapshot()` shows the dialog fields with refs, for example:
`textbox "How many days is your notice period?" [ref=151]`. Fill them with `page.fill("@151", "0")`.

To read the dialog text (questions, page number, errors), walk the shadow roots:
```js
const text = await page.evaluate(() => {
  const parts = [];
  const walk = (root) => {
    root.querySelectorAll('[role=dialog], .artdeco-modal').forEach((d) => parts.push(d.innerText));
    root.querySelectorAll('*').forEach((e) => e.shadowRoot && walk(e.shadowRoot));
  };
  walk(document);
  return parts.join('\n').slice(0, 3000);
});
console.log(text);
```
If that prints nothing, use `page.snapshot()` and read the dialog part.

## Open a job and start
- In the job list, click the company name: `text="<company>" >> nth=0`. Job titles repeat, so they are often ambiguous.
- Start: `page.click('button[aria-label="Easy Apply to this job"]')`.

## Move through the pages
- The page also has a "Next" link under the job list. The dialog's button is the first match:
  `page.click('button:has-text("Next") >> nth=0')`.
- Then `button:has-text("Review") >> nth=0`, then `button:has-text("Submit application") >> nth=0`.
- After each click, wait 2 seconds and read the dialog again. Fix any error before moving on.

## Pages you will see
1. Contact info: name, phone and email are already filled. The email list only has the account email.
2. Resume: the latest resume is already selected.
3. Questions: answer from the candidate facts. Numbers only where it asks for a number.
4. Review: untick "Follow company" (a checkbox near the bottom), then submit.

## Done
LinkedIn shows "Your application was sent to <company>". Close it with `button:has-text("Not now") >> nth=0`.

## Number fields

Some questions only accept a number and show "Invalid input" otherwise.
Type digits only. "12 LPA" means 1200000 rupees. "6 years" means 6.
If the label says "in lakhs" or "LPA", type 12.

## Uploading a resume

On the resume page there is an "Upload resume" button. It opens a file chooser:

```js
const chooserPromise = page.waitForFileChooser({ timeout: 10_000 });
await page.click('button:has-text("Upload resume")');
const chooser = await chooserPromise;
await chooser.setFiles("/absolute/path/resume.pdf");
```

After the upload, the new file appears at the top of the list. Check that it is selected before Next.
