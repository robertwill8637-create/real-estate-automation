# Daily KPI Tracker — for the Felix Marketing KPI Tracker sheet

`DailyKpiTracker.gs` adds **daily metric tracking** to the Google Sheet you
already use (`Felix_Marketing_KPI_Tracker`). It does not create a new file and
it does not change any of your existing tabs — it only adds three new tabs:

- **PPL — Daily**
- **SMS — Daily**
- **Bandit Signs — Daily**

Each daily tab is laid out in three side-by-side blocks so you can watch a
metric move from one timeframe to the next:

| Block | What it is | How it's filled |
|-------|------------|-----------------|
| **DAILY LOG** (left) | One row per calendar day | You type the blue cells |
| **WEEKLY ROLLUP** (middle) | Totals per week (Mon–Sun) | Auto (SUMIFS from the daily rows) |
| **MONTHLY ROLLUP** (right) | Totals per month | Auto (SUMIFS from the daily rows) |

Metrics match your existing monthly trackers: **Spend, Leads, Appts,
Contracts, Deals, Revenue**, plus auto-calculated **Cost/Lead, Cost/Deal,
conversion %s, and ROI**. A small weekly **sparkline strip** at the top shows
the Leads / Deals / Revenue trend at a glance.

You only ever type into the **blue** cells (Spend → Revenue) on the DAILY LOG.
Everything else — the daily ratios and the entire weekly/monthly rollups —
calculates itself.

## Install (one time, ~1 minute)

1. Open the **Felix_Marketing_KPI_Tracker** sheet.
2. **Extensions → Apps Script**.
3. Delete whatever is in the editor, paste the full contents of
   `DailyKpiTracker.gs`, and click **Save** (💾).
4. In the function dropdown at the top, choose **`buildDailyTrackers`**, then
   click **Run**.
5. Google will ask for permission the first time — approve it. The script only
   edits *this* spreadsheet.
6. Switch back to the sheet. The three **— Daily** tabs are now there.

## Re-running / changing the date range

- Re-running `buildDailyTrackers` is safe — it rebuilds the three daily tabs
  from scratch (your typed numbers on those tabs would be replaced, so only
  re-run when you want a fresh build, e.g. after changing the date range).
- The log is pre-dated **Jun 1 2026 → Dec 31 2026**. To change it, edit
  `START_DATE` / `END_DATE` at the top of the script and run again.

## Notes

- Daily ROI and daily conversion rates are naturally noisy (spend one day,
  revenue lands another) — the **weekly and monthly** columns are where the
  real trend lives. That's why they sit right next to the daily entry.
- The daily tabs are self-contained and don't alter your Dashboard math. If you
  later want your existing monthly PPL/SMS/Bandit tabs to pull from these, you
  can point them at the MONTHLY ROLLUP columns.
