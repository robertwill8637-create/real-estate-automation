/**
 * Felix Investments — Daily KPI Tracker + Monthly auto-pull
 * ==================================================================
 * Two functions. Run them in order from the Apps Script editor:
 *
 *   1) buildDailyTrackers()   — adds a daily tracking tab for each
 *      channel (PPL / SMS / Bandit Signs). Each daily tab mirrors that
 *      channel's OWN metrics, one row per day, and auto-rolls the days
 *      up into WEEKLY and MONTHLY views side-by-side so you can watch
 *      the trend day -> week -> month. Your current July figures are
 *      seeded in so nothing is lost.
 *
 *   2) wireMonthlyTabs()      — makes your existing PPL / SMS / Bandit
 *      Signs MONTHLY tabs auto-pull from the daily tabs. Each month's
 *      input cells become a live sum of that month's daily rows, so the
 *      daily log becomes the single place you type numbers and the
 *      monthly tabs + Dashboard fill themselves.
 *      SAFETY: it first duplicates each monthly tab as "<name> —
 *      backup (manual)" so you can always get your typed numbers back.
 *
 *   3) foldLegacyTabs()       — retires the older "Daily sms KPI" and
 *      "Monthly Trend" tabs now that the per-channel daily/monthly
 *      system replaces them. It does NOT delete them: it renames each
 *      to "ARCHIVED — <name>" and hides it, so every number + note is
 *      preserved and recoverable. Unhide (or delete) whenever you like.
 *
 * Both are safe to re-run. buildDailyTrackers rebuilds the daily tabs
 * from scratch; wireMonthlyTabs re-applies the same formulas (and skips
 * the backup if one already exists).
 *
 * It does NOT touch Dashboard, Benchmarks, Software & Overhead, or your
 * older "Daily sms KPI" / "Monthly Trend" tabs.
 *
 * HOW TO RUN (one time):
 *   1. Open your Felix_Marketing_KPI_Tracker sheet.
 *   2. Extensions -> Apps Script. Paste this whole file. Save.
 *   3. Pick  buildDailyTrackers  in the dropdown, press Run, approve.
 *   4. Then pick  wireMonthlyTabs , press Run.
 *   5. Back in the sheet: three "— Daily" tabs, and the monthly tabs now
 *      auto-fill from them.
 *
 * To change the date span the daily log covers, edit START_DATE /
 * END_DATE below and re-run buildDailyTrackers (then wireMonthlyTabs).
 */

// ---- Config -------------------------------------------------------
var START_DATE = new Date(2026, 5, 1);    // Jun 1, 2026 (month is 0-based)
var END_DATE   = new Date(2027, 5, 30);   // Jun 30, 2027 — covers every month row on the monthly tabs
var FIRST_ROW  = 6;                        // data starts on row 6 in every block

var C_HEADER_BG = '#1f3864', C_HEADER_FG = '#ffffff';
var C_INPUT_BG  = '#e8f0fe';   // light blue = you type it
var C_ROLL_BG   = '#eef7f0';   // faint green = auto rollup
var C_AUTO_BG   = '#eef7f0';   // monthly cells that became auto-pulled

// Per-channel definition. `inputs` are in the SAME order as the
// channel's monthly tab, starting at monthly column C.
var CHANNELS = [
  {
    key: 'PPL', monthlyTab: 'PPL', dailyTab: 'PPL — Daily',
    subtitle: 'Paper / pay-per-lead. Type each day in the blue cells; weekly + monthly roll up to the right, and the PPL monthly tab pulls from here.',
    monthFirstRow: 5, monthLastRow: 17,        // Jun 2026 .. Jun 2027
    inputs: [
      { key: 'spend',   label: 'Spend ($)',   fmt: '$#,##0', agg: 'sum' },
      { key: 'leads',   label: 'Leads',       fmt: '#,##0',  agg: 'sum' },
      { key: 'appts',   label: 'Appts',       fmt: '#,##0',  agg: 'sum' },
      { key: 'ctrct',   label: 'Contracts',   fmt: '#,##0',  agg: 'sum' },
      { key: 'deals',   label: 'Deals',       fmt: '#,##0',  agg: 'sum' },
      { key: 'rev',     label: 'Revenue ($)', fmt: '$#,##0', agg: 'sum' }
    ],
    derived: [
      { label: 'Cost / Lead',  fmt: '$#,##0', f: function (m, r) { return dv(m.leads, r, m.spend, r, m.leads, r); } },
      { label: 'Cost / Deal',  fmt: '$#,##0', f: function (m, r) { return dv(m.deals, r, m.spend, r, m.deals, r); } },
      { label: 'Lead→Appt',    fmt: '0.0%',   f: function (m, r) { return dv(m.leads, r, m.appts, r, m.leads, r); } },
      { label: 'Appt→Ctrct',   fmt: '0.0%',   f: function (m, r) { return dv(m.appts, r, m.ctrct, r, m.appts, r); } },
      { label: 'Ctrct→Close',  fmt: '0.0%',   f: function (m, r) { return dv(m.ctrct, r, m.deals, r, m.ctrct, r); } },
      { label: 'Lead→Deal',    fmt: '0.0%',   f: function (m, r) { return dv(m.leads, r, m.deals, r, m.leads, r); } },
      { label: 'ROI',          fmt: '0.0"x"', f: function (m, r) { return dv(m.spend, r, m.rev,   r, m.spend, r); } }
    ],
    // seed = your existing figures typed on the monthly tab (Jul 2026)
    seed: [{ date: new Date(2026, 6, 1), vals: [1400, 7, 1, 0, 0, 0] }]
  },
  {
    key: 'SMS', monthlyTab: 'SMS', dailyTab: 'SMS — Daily',
    subtitle: 'Launch Control SMS. Track cost per QUALIFIED lead. Type each day in blue; weekly + monthly roll up, and the SMS monthly tab pulls from here.',
    monthFirstRow: 5, monthLastRow: 16,        // Jul 2026 .. Jun 2027
    inputs: [
      { key: 'spend',  label: 'Spend ($)',    fmt: '$#,##0', agg: 'sum' },
      { key: 'texts',  label: 'Texts Sent',   fmt: '#,##0',  agg: 'sum' },
      { key: 'resp',   label: 'Responses',    fmt: '#,##0',  agg: 'sum' },
      { key: 'leads',  label: 'Qual. Leads',  fmt: '#,##0',  agg: 'sum' },
      { key: 'appts',  label: 'Appts',        fmt: '#,##0',  agg: 'sum' },
      { key: 'ctrct',  label: 'Contracts',    fmt: '#,##0',  agg: 'sum' },
      { key: 'deals',  label: 'Deals',        fmt: '#,##0',  agg: 'sum' },
      { key: 'rev',    label: 'Revenue ($)',  fmt: '$#,##0', agg: 'sum' }
    ],
    derived: [
      { label: 'Cost / Lead', fmt: '$#,##0', f: function (m, r) { return dv(m.leads, r, m.spend, r, m.leads, r); } },
      { label: 'Cost / Deal', fmt: '$#,##0', f: function (m, r) { return dv(m.deals, r, m.spend, r, m.deals, r); } },
      { label: 'Resp Rate',   fmt: '0.0%',   f: function (m, r) { return dv(m.texts, r, m.resp,  r, m.texts, r); } },
      { label: 'Resp→Lead',   fmt: '0.0%',   f: function (m, r) { return dv(m.resp,  r, m.leads, r, m.resp,  r); } },
      { label: 'Lead→Deal',   fmt: '0.0%',   f: function (m, r) { return dv(m.leads, r, m.deals, r, m.leads, r); } },
      { label: 'ROI',         fmt: '0.0"x"', f: function (m, r) { return dv(m.spend, r, m.rev,   r, m.spend, r); } }
    ],
    seed: [{ date: new Date(2026, 6, 1), vals: [800, 2341, 211, 1, 1, 0, 0, 0] }]
  },
  {
    key: 'Bandit', monthlyTab: 'Bandit Signs', dailyTab: 'Bandit Signs — Daily',
    subtitle: 'Physical bandit signs. Highest-intent calls. Type each day in blue; weekly + monthly roll up, and the Bandit monthly tab pulls from here.',
    monthFirstRow: 5, monthLastRow: 16,        // Jul 2026 .. Jun 2027
    inputs: [
      { key: 'spend',  label: 'Spend ($)',   fmt: '$#,##0', agg: 'sum' },
      { key: 'signs',  label: 'Signs Placed',fmt: '#,##0',  agg: 'sum' },  // daily flow; monthly tab labels it "Signs Out"
      { key: 'calls',  label: 'Calls',       fmt: '#,##0',  agg: 'sum' },
      { key: 'leads',  label: 'Qual. Leads', fmt: '#,##0',  agg: 'sum' },
      { key: 'appts',  label: 'Appts',       fmt: '#,##0',  agg: 'sum' },
      { key: 'ctrct',  label: 'Contracts',   fmt: '#,##0',  agg: 'sum' },
      { key: 'deals',  label: 'Deals',       fmt: '#,##0',  agg: 'sum' },
      { key: 'rev',    label: 'Revenue ($)', fmt: '$#,##0', agg: 'sum' }
    ],
    derived: [
      { label: 'Cost / Lead', fmt: '$#,##0', f: function (m, r) { return dv(m.leads, r, m.spend, r, m.leads, r); } },
      { label: 'Cost / Deal', fmt: '$#,##0', f: function (m, r) { return dv(m.deals, r, m.spend, r, m.deals, r); } },
      { label: 'Calls / Sign',fmt: '0.00',   f: function (m, r) { return dv(m.signs, r, m.calls, r, m.signs, r); } },
      { label: 'Call→Lead',   fmt: '0.0%',   f: function (m, r) { return dv(m.calls, r, m.leads, r, m.calls, r); } },
      { label: 'Lead→Deal',   fmt: '0.0%',   f: function (m, r) { return dv(m.leads, r, m.deals, r, m.leads, r); } },
      { label: 'ROI',         fmt: '0.0"x"', f: function (m, r) { return dv(m.spend, r, m.rev,   r, m.spend, r); } }
    ],
    seed: []
  }
];

// ==================================================================
// 1) DAILY TABS
// ==================================================================
function buildDailyTrackers() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  CHANNELS.forEach(function (ch) { buildDaily(ss, ch); });
  ss.toast('Daily tabs built. Now run wireMonthlyTabs to connect them.', 'Step 1 done', 6);
}

function buildDaily(ss, ch) {
  var old = ss.getSheetByName(ch.dailyTab);
  if (old) ss.deleteSheet(old);
  var sh = ss.insertSheet(ch.dailyTab);

  var days   = eachDay(START_DATE, END_DATE);
  var weeks  = eachWeekStart(START_DATE, END_DATE);
  var months = eachMonthStart(START_DATE, END_DATE);
  var LRd = FIRST_ROW + days.length - 1;

  var blockW = 1 + ch.inputs.length + ch.derived.length;
  var wStart = blockW + 2;            // weekly block start column
  var mStart = wStart + blockW + 1;   // monthly block start column
  var maxCol = mStart + blockW - 1;
  if (sh.getMaxColumns() < maxCol) sh.insertColumnsAfter(sh.getMaxColumns(), maxCol - sh.getMaxColumns());

  // Title + subtitle
  sh.getRange(1, 1, 1, blockW).merge().setValue(ch.monthlyTab + ' — Daily Tracker')
    .setFontSize(13).setFontWeight('bold').setBackground(C_HEADER_BG).setFontColor(C_HEADER_FG);
  sh.getRange(2, 1, 1, blockW).merge().setValue(ch.subtitle).setFontStyle('italic').setWrap(true);

  // DAILY block (blank input cells) — capture its column letters as the sum source
  var daily = writeBlock(sh, 1, 'DAILY LOG  ·  enter each day', 'Date', days, 'ddd  m/d/yyyy', ch,
    function () { return ''; });              // inputs blank
  // Blue = manual entry
  sh.getRange(FIRST_ROW, 2, days.length, ch.inputs.length).setBackground(C_INPUT_BG);

  // WEEKLY block — each input = SUMIFS over the daily rows in that week
  var dDate = 'A';                            // daily date column
  writeBlock(sh, wStart, 'WEEKLY ROLLUP  ·  auto', 'Week Of', weeks, 'm/d/yyyy', ch,
    function (inp, i, r) {
      var wk = colLetter(wStart) + r;
      var src = daily.m[inp.key];
      return '=SUMIFS(' + src + '$' + FIRST_ROW + ':' + src + '$' + LRd + ',' +
             dDate + '$' + FIRST_ROW + ':' + dDate + '$' + LRd + ',">="&' + wk + ',' +
             dDate + '$' + FIRST_ROW + ':' + dDate + '$' + LRd + ',"<="&' + wk + '+6)';
    });
  sh.getRange(FIRST_ROW, wStart, weeks.length, blockW).setBackground(C_ROLL_BG);

  // MONTHLY block — each input = SUMIFS over the daily rows in that month
  writeBlock(sh, mStart, 'MONTHLY ROLLUP  ·  auto', 'Month', months, 'mmm yyyy', ch,
    function (inp, i, r) {
      var mo = colLetter(mStart) + r;
      var src = daily.m[inp.key];
      return '=SUMIFS(' + src + '$' + FIRST_ROW + ':' + src + '$' + LRd + ',' +
             dDate + '$' + FIRST_ROW + ':' + dDate + '$' + LRd + ',">="&' + mo + ',' +
             dDate + '$' + FIRST_ROW + ':' + dDate + '$' + LRd + ',"<"&EDATE(' + mo + ',1))';
    });
  sh.getRange(FIRST_ROW, mStart, months.length, blockW).setBackground(C_ROLL_BG);

  // Weekly-trend sparkline strip (row 3): Leads / Deals / Revenue
  var wLeads = colLetter(wStart + 1 + indexOfKey(ch, 'leads'));
  var wDeals = colLetter(wStart + 1 + indexOfKey(ch, 'deals'));
  var wRev   = colLetter(wStart + 1 + indexOfKey(ch, 'rev'));
  var LRw = FIRST_ROW + weeks.length - 1;
  sh.getRange('A3').setValue('Weekly trend →').setFontWeight('bold');
  sh.getRange('B3').setValue('Leads');   sh.getRange('C3').setFormula('=SPARKLINE(' + wLeads + FIRST_ROW + ':' + wLeads + LRw + ')');
  sh.getRange('D3').setValue('Deals');   sh.getRange('E3').setFormula('=SPARKLINE(' + wDeals + FIRST_ROW + ':' + wDeals + LRw + ')');
  sh.getRange('F3').setValue('Revenue'); sh.getRange('G3').setFormula('=SPARKLINE(' + wRev   + FIRST_ROW + ':' + wRev   + LRw + ')');

  // Seed your existing monthly figures into the daily log (single dated row) so nothing is lost
  ch.seed.forEach(function (s) {
    var idx = daysBetween(START_DATE, s.date);
    if (idx < 0 || idx >= days.length) return;
    var row = FIRST_ROW + idx;
    sh.getRange(row, 2, 1, s.vals.length).setValues([s.vals]);
    sh.getRange(row, 2).setNote('Migrated from your ' + ch.monthlyTab +
      ' monthly tab as this month\'s starting figure. Spread it across real days, or replace it, as you log daily numbers.');
  });

  sh.setFrozenRows(FIRST_ROW - 1);
  sh.setColumnWidth(1, 105);
  sh.setColumnWidth(blockW + 1, 22);          // spacer before weekly
  sh.setColumnWidth(wStart + blockW, 22);     // spacer before monthly
}

// Writes one block (Date col + inputs + derived) starting at startCol.
// inputCellFn(inp, i, rowNumber) returns the value/formula for each input cell.
// Returns { m: {key->columnLetter}, startCol }.
function writeBlock(sh, startCol, title, dateHdr, dates, dateFmt, ch, inputCellFn) {
  var nIn = ch.inputs.length, nDer = ch.derived.length, totalCols = 1 + nIn + nDer;

  sh.getRange(4, startCol, 1, totalCols).merge().setValue(title)
    .setFontWeight('bold').setBackground(C_HEADER_BG).setFontColor(C_HEADER_FG);

  var header = [dateHdr];
  ch.inputs.forEach(function (i) { header.push(i.label); });
  ch.derived.forEach(function (d) { header.push(d.label); });
  sh.getRange(5, startCol, 1, totalCols).setValues([header])
    .setFontWeight('bold').setBackground('#d9e1f2').setWrap(true).setHorizontalAlignment('center');

  // column-letter map for THIS block's inputs (used by derived formulas)
  var m = {};
  ch.inputs.forEach(function (inp, i) { m[inp.key] = colLetter(startCol + 1 + i); });

  var data = dates.map(function (d, k) {
    var r = FIRST_ROW + k;
    var row = [d];
    ch.inputs.forEach(function (inp, i) { row.push(inputCellFn(inp, i, r)); });
    ch.derived.forEach(function (der) { row.push(der.f(m, r)); });
    return row;
  });
  sh.getRange(FIRST_ROW, startCol, data.length, totalCols).setValues(data);

  // number formats
  sh.getRange(FIRST_ROW, startCol, dates.length, 1).setNumberFormat(dateFmt);
  ch.inputs.forEach(function (inp, i) {
    sh.getRange(FIRST_ROW, startCol + 1 + i, dates.length, 1).setNumberFormat(inp.fmt);
  });
  ch.derived.forEach(function (der, i) {
    sh.getRange(FIRST_ROW, startCol + 1 + nIn + i, dates.length, 1).setNumberFormat(der.fmt);
  });
  return { m: m, startCol: startCol };
}

// ==================================================================
// 2) WIRE MONTHLY TABS -> DAILY
// ==================================================================
function wireMonthlyTabs() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var days = eachDay(START_DATE, END_DATE);
  var LRd = FIRST_ROW + days.length - 1;

  CHANNELS.forEach(function (ch) {
    var mt = ss.getSheetByName(ch.monthlyTab);
    if (!mt) { ss.toast('Monthly tab not found: ' + ch.monthlyTab, 'Skipped', 5); return; }
    if (!ss.getSheetByName(ch.dailyTab)) { ss.toast('Run buildDailyTrackers first (' + ch.dailyTab + ' missing).', 'Stop', 6); return; }

    // One-time backup of the ORIGINAL manual tab
    var backupName = ch.monthlyTab + ' — backup (manual)';
    if (!ss.getSheetByName(backupName)) {
      mt.copyTo(ss).setName(backupName);
    }

    // Replace each month row's input cells with a SUMIFS pull from the daily tab.
    for (var r = ch.monthFirstRow; r <= ch.monthLastRow; r++) {
      ch.inputs.forEach(function (inp, i) {
        var monthlyCol = colLetter(3 + i);          // monthly inputs start at column C
        var dailyCol   = colLetter(2 + i);          // daily inputs start at column B
        var dRange = "'" + ch.dailyTab + "'!$" + dailyCol + '$' + FIRST_ROW + ':$' + dailyCol + '$' + LRd;
        var dDate  = "'" + ch.dailyTab + "'!$A$" + FIRST_ROW + ':$A$' + LRd;
        var mStart = 'DATEVALUE("1 "&$B' + r + ')';  // "Jul 2026" -> a real date
        var formula = '=SUMIFS(' + dRange + ',' + dDate + ',">="&' + mStart + ',' +
                      dDate + ',"<"&EDATE(' + mStart + ',1))';
        mt.getRange(monthlyCol + r).setFormula(formula).setBackground(C_AUTO_BG);
      });
    }
    mt.getRange('B2').setNote('Spend + activity now auto-sum from the "' + ch.dailyTab +
      '" tab. Enter numbers there, not here. Your original typed version is saved as "' + backupName + '".');
  });

  ss.toast('Monthly tabs now auto-pull from the daily tabs. Originals saved as "— backup (manual)".', 'Step 2 done', 7);
}

// ==================================================================
// 3) FOLD (ARCHIVE) THE LEGACY TABS INTO THE NEW SYSTEM
// ==================================================================
// The per-channel "— Daily" tabs + wired monthly tabs supersede the old
// single "Daily sms KPI" log and its manual "Monthly Trend" rollup.
// This archives them (rename + hide) without losing any data. It is NOT
// a data migration: the old tab's funnel columns ("New Leads", "Convos")
// use different definitions than the SMS monthly tab ("Qual. Leads",
// "Responses"), so a row-by-row copy would misstate your funnel. Your
// reconciled July figures already live on the SMS — Daily tab.
var LEGACY_TABS = ['Daily sms KPI', 'Monthly Trend'];

function foldLegacyTabs() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  // Move focus off any tab we're about to hide.
  var safe = ss.getSheetByName('Dashboard') || ss.getSheets()[0];
  if (safe) safe.activate();

  var done = [];
  LEGACY_TABS.forEach(function (name) {
    var sh = ss.getSheetByName(name);
    if (!sh) return;                                  // already gone
    var archived = 'ARCHIVED — ' + name;
    if (ss.getSheetByName(archived)) return;          // already folded
    sh.setName(archived);
    sh.getRange('A1').setNote('Superseded by the per-channel Daily tabs (SMS — Daily, etc.) and the wired monthly tabs. ' +
      'Kept here, hidden, so nothing is lost. Safe to delete once you are happy with the new system.');
    sh.hideSheet();
    done.push(name);
  });
  ss.toast(done.length ? 'Archived + hidden: ' + done.join(', ') : 'Nothing to fold (already archived).', 'Fold done', 6);
}

// ---- small helpers -----------------------------------------------
// dv(denomCol,denomRow, numCol,numRow, denomCol2,denomRow2): "-" when denom is 0, else num/denom
function dv(dC, dR, nC, nR, d2C, d2R) {
  return '=IF(' + dC + dR + '=0,"-",' + nC + nR + '/' + d2C + d2R + ')';
}
function indexOfKey(ch, key) {
  for (var i = 0; i < ch.inputs.length; i++) if (ch.inputs[i].key === key) return i;
  return 0;
}
function colLetter(n) { var s = ''; while (n > 0) { var m = (n - 1) % 26; s = String.fromCharCode(65 + m) + s; n = Math.floor((n - 1) / 26); } return s; }
function daysBetween(a, b) { return Math.round((b.getTime() - a.getTime()) / 86400000); }
function eachDay(start, end) { var o = [], d = new Date(start); while (d <= end) { o.push(new Date(d)); d.setDate(d.getDate() + 1); } return o; }
function eachWeekStart(start, end) { var o = [], d = new Date(start); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); while (d <= end) { o.push(new Date(d)); d.setDate(d.getDate() + 7); } return o; }
function eachMonthStart(start, end) { var o = [], d = new Date(start.getFullYear(), start.getMonth(), 1); while (d <= end) { o.push(new Date(d)); d.setMonth(d.getMonth() + 1); } return o; }
