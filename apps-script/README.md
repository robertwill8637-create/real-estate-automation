# Daily KPI Tracker + Monthly auto-pull — for Felix_Marketing_KPI_Tracker

`DailyKpiTracker.gs` adds **daily metric tracking** for each marketing channel
to the Google Sheet you already use, and then wires your existing **monthly**
tabs to fill themselves from that daily data. It does not create a new file.

It touches only:

- **adds** `PPL — Daily`, `SMS — Daily`, `Bandit Signs — Daily`
- **rewires** the input cells on your existing `PPL`, `SMS`, `Bandit Signs`
  monthly tabs to auto-sum from the daily tabs (after backing each one up)

It does **not** change Dashboard, Benchmarks, Software & Overhead, or your
older `Daily sms KPI` / `Monthly Trend` tabs.

## What you get

Each `— Daily` tab mirrors **that channel's own metrics** (they differ):

| Channel | Metrics tracked daily |
|---------|-----------------------|
| PPL     | Spend, Leads, Appts, Contracts, Deals, Revenue |
| SMS     | Spend, Texts Sent, Responses, Qual. Leads, Appts, Contracts, Deals, Revenue |
| Bandit  | Spend, Signs Placed, Calls, Qual. Leads, Appts, Contracts, Deals, Revenue |

Layout on each daily tab — three blocks side by side:

| DAILY LOG (left) | → | WEEKLY ROLLUP (middle) | → | MONTHLY ROLLUP (right) |
|---|---|---|---|---|
| one row per day, you type the **blue** cells | | auto totals per week (Mon–Sun) | | auto totals per month |

Plus a weekly **sparkline strip** (Leads / Deals / Revenue) up top, and the
same Cost/Lead, Cost/Deal, conversion %, and ROI columns your monthly tabs use.

Once wired, **the daily log is the only place you type numbers.** The channel's
monthly tab and the Dashboard aggregate up automatically.

## Install (two steps)

1. Open **Felix_Marketing_KPI_Tracker** → **Extensions → Apps Script**.
2. Delete what's in the editor, paste all of `DailyKpiTracker.gs`, **Save**.
3. Pick **`buildDailyTrackers`** in the dropdown → **Run** → approve the prompt.
   (Builds the three daily tabs and seeds your current July figures.)
4. Pick **`wireMonthlyTabs`** → **Run**.
   (Points the monthly tabs at the daily tabs. First run also saves each
   monthly tab as `… — backup (manual)`.)
5. *(optional)* Pick **`foldLegacyTabs`** → **Run**.
   (Retires the older `Daily sms KPI` / `Monthly Trend` tabs, now that the
   per-channel system replaces them. Renames each to `ARCHIVED — <name>`
   and hides it — nothing is deleted, so unhide or delete anytime.)

## Safety & notes

- **Your existing numbers are preserved.** Your typed July figures are copied
  into the daily log (as a single dated starter row with a cell note), so after
  wiring the monthly tabs re-derive the exact same totals. Each monthly tab is
  also duplicated as `… — backup (manual)` before it's rewired — delete a wired
  tab's formulas and paste the backup back to fully revert.
- **Bandit "Signs Out":** the daily tab treats signs as *Signs Placed that day*
  (a daily flow that sums up), feeding the monthly "Signs Out" column. If you'd
  rather track the standing count of signs deployed, keep that column manual.
- **Don't double-count the seed:** the July starter row holds this month's
  numbers as one lump. As you start logging real per-day rows, spread that lump
  across the days or clear it.
- Re-running is safe: `buildDailyTrackers` rebuilds the daily tabs;
  `wireMonthlyTabs` re-applies the formulas and won't overwrite an existing
  backup.
- Date span defaults to **Jun 2026 → Jun 2027** (covers every month row on the
  monthly tabs). Change `START_DATE` / `END_DATE` at the top and re-run both.
- **Legacy tabs:** `foldLegacyTabs` archives (not deletes) `Daily sms KPI` and
  `Monthly Trend`. It deliberately does *not* copy their rows into `SMS — Daily`,
  because the old tab's `New Leads` / `Convos` columns use different funnel
  definitions than the SMS monthly tab's `Qual. Leads` / `Responses` (e.g. the
  old log shows 5 "new leads" for early July while your reconciled monthly is 1
  qualified lead). Your reconciled July total is already seeded on `SMS — Daily`.
