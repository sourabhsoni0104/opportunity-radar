# Opportunity Radar

A self-updating board of internships, research programmes, fellowships, hackathons and women-in-tech programmes, with real countdowns.

**[Open the board](https://sourabhsoni0104.github.io/opportunity-radar/)**

- Filter by category, search, and share a filtered view by copying the link
- Save listings and mark the ones you applied to (kept in your browser)
- Add all deadlines to your calendar with [`deadlines.ics`](deadlines.ics)
- Prep notes for each category
- Optional reminder emails: daily from five days out, three a day in the last 24 hours

It runs on GitHub Actions and GitHub Pages, so it costs nothing.

## Add or change a listing

Edit **`curated.json`**. Do not edit `opportunities.json`, `data.js` or `deadlines.ics`; they are rebuilt from it each morning.

```json
{
  "id": "gsoc-27",
  "section": "tech",
  "title": "Google Summer of Code 2027",
  "org": "Google",
  "deadline": "2027-04-06",
  "confirmed": false,
  "url": "https://summerofcode.withgoogle.com/",
  "note": "Start contributing to an organisation early."
}
```

`section` is one of `tech`, `quant`, `research`, `fellowship`, `hackathon`, `women`, `startup`. Use `null` as the deadline for rolling programmes, and `"confirmed": false` when the date is a guess from last year.

A typo cannot take the board down. Every push is checked, and if `curated.json` is broken the morning run uses the last good copy and reports the error.

To see your change straight away:

```sh
python scraper/update_opportunities.py    # Python 3.10+, nothing to install
python -m http.server                     # then open http://localhost:8000
python -m unittest discover -s tests
```

## Run your own copy

1. **Fork** this repo.
2. **Pages:** Settings → Pages → Deploy from a branch → `main`, `/ (root)`.
3. **Actions:** open the Actions tab and enable workflows. Pick **Opportunity Radar** → **Run workflow** to test.
4. **Reminder emails (optional):**
   1. Turn on 2-Step Verification for your Google account.
   2. Create an app password at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
   3. In Settings → Secrets and variables → Actions, add `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` and `BOARD_URL` (your Pages link).

If the board says it has not refreshed for days, look at the Actions tab. GitHub switches off scheduled workflows after 60 days without activity in the repo; press **Enable workflow** to restart it.

### Calendar

Opening `deadlines.ics` imports the deadlines once. To keep them updated, use **From URL** in Google Calendar with `https://<you>.github.io/opportunity-radar/deadlines.ics`.

## Where listings come from

Curated entries are maintained by hand. Internship postings come from the [SimplifyJobs Summer 2027 tracker](https://github.com/SimplifyJobs/Summer2027-Internships): active software, data and quant roles open to bachelor's students, with India first, then remote, then the newest elsewhere. Dates marked EST. are estimates, so always check the official page.
