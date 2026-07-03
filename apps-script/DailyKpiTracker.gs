/**
 * Felix Investments — Daily KPI Tracker builder
 * ------------------------------------------------------------------
 * Adds a DAILY tracking tab for each marketing channel (PPL, SMS,
 * Bandit Signs) to the spreadsheet you already use. Each tab lets you
 * type one row per day, and it auto-rolls those daily numbers up into
 * WEEKLY and MONTHLY views side-by-side so you can watch the trend
 * from day -> week -> month.
 *
 * It does NOT touch your existing tabs (Dashboard, PPL, SMS, Bandit
 * Signs, Benchmarks, etc.). It only adds new "— Daily" tabs, and it is
 * safe to re-run: re-running rebuilds those daily tabs from scratch.
 *
 * HOW TO RUN (one time):
 *   1. Open your Felix_Marketing_KPI_Tracker sheet.
 *   2. Extensions  ->  Apps Script.
 *   3. Delete anything in the editor, paste this whole file, click Save.
 *   4. In the function dropdown pick  buildDailyTrackers  and press Run.
 *   5. Approve the one-time permission prompt (it only edits THIS sheet).
 *   6. Go back to the sheet — three new "— Daily" tabs are there.
 *
 * To change the date range the log covers, edit START_DATE / END_DATE
 * below and re-run.
 */

// ---- Config -------------------------------------------------------
var CHANNELS   = ['PPL', 'SMS', 'Bandit Signs'];   // one daily tab each
var START_DATE = new Date(2026, 5, 1);             // Jun 1, 2026  (month is 0-based)
var END_DATE   = new Date(2026, 11, 31);           // Dec 31, 2026

// Palette (matches the "blue = you type it in" convention of the sheet)
var C_HEADER_BG = '#1f3864';
var C_HEADER_FG = '#ffffff';
var C_INPUT_BG  = '#e8f0fe';   // light blue = manual entry
var C_TITLE_BG  = '#1f3864';
var C_ROLLUP_BG = '#0b6b3a';   // green = auto-calculated rollups

function buildDailyTrackers() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  CHANNELS.forEach(function (name) { buildOneChannel(ss, name); });
  ss.toast('Daily tracking tabs built: ' + CHANNELS.join(', '), 'Done', 5);
}

function buildOneChannel(ss, channel) {
  var tabName = channel + ' — Daily';

  // Idempotent: drop and recreate so re-running is safe.
  var existing = ss.getSheetByName(tabName);
  if (existing) ss.deleteSheet(existing);
  var sh = ss.insertSheet(tabName);

  // ---- Build the day / week / month buckets ----------------------
  var days   = eachDay(START_DATE, END_DATE);
  var weeks  = eachWeekStart(START_DATE, END_DATE);   // Mondays
  var months = eachMonthStart(START_DATE, END_DATE);  // 1st of month

  var firstRow = 6;                       // data starts here for every block
  var LR  = firstRow + days.length   - 1; // last daily row
  var LRw = firstRow + weeks.length  - 1; // last weekly row
  var LRm = firstRow + months.length - 1; // last monthly row

  // Make sure the sheet is wide enough (we use through column AL = 38).
  var needCols = 38;
  if (sh.getMaxColumns() < needCols) {
    sh.insertColumnsAfter(sh.getMaxColumns(), needCols - sh.getMaxColumns());
  }

  // ---- Titles & instructions -------------------------------------
  sh.getRange('A1:N1').merge()
    .setValue(channel + ' — Daily Tracker')
    .setFontSize(13).setFontWeight('bold')
    .setBackground(C_TITLE_BG).setFontColor(C_HEADER_FG)
    .setVerticalAlignment('middle');
  sh.getRange('A2:N2').merge()
    .setValue('Type one row per day in the blue cells (left). WEEKLY and MONTHLY totals auto-calculate to the right — that is where the trend shows.')
    .setFontStyle('italic').setWrap(true);

  // Weekly trend sparklines strip
  sh.getRange('A3').setValue('Weekly trend →').setFontWeight('bold');
  sh.getRange('B3').setValue('Leads');   sh.getRange('C3').setFormula('=SPARKLINE(R' + firstRow + ':R' + LRw + ')');
  sh.getRange('D3').setValue('Deals');   sh.getRange('E3').setFormula('=SPARKLINE(U' + firstRow + ':U' + LRw + ')');
  sh.getRange('F3').setValue('Revenue'); sh.getRange('G3').setFormula('=SPARKLINE(V' + firstRow + ':V' + LRw + ')');

  // ---- Section headers (row 4) -----------------------------------
  sectionHeader(sh, 'A4:N4', 'DAILY LOG  ·  enter each day');
  sectionHeader(sh, 'P4:Z4', 'WEEKLY ROLLUP  ·  auto');
  sectionHeader(sh, 'AB4:AL4', 'MONTHLY ROLLUP  ·  auto');

  // ---- Column headers (row 5) ------------------------------------
  var dailyHead = ['Date', 'Spend ($)', 'Leads', 'Appts', 'Contracts', 'Deals',
                   'Revenue ($)', 'Cost/Lead', 'Cost/Deal', 'Lead→Appt',
                   'Appt→Ctrct', 'Ctrct→Close', 'Lead→Deal', 'ROI'];
  var rollHead  = ['Week Of', 'Spend', 'Leads', 'Appts', 'Contracts', 'Deals',
                   'Revenue', 'Cost/Lead', 'Cost/Deal', 'Lead→Deal', 'ROI'];
  var monthHead = ['Month', 'Spend', 'Leads', 'Appts', 'Contracts', 'Deals',
                   'Revenue', 'Cost/Lead', 'Cost/Deal', 'Lead→Deal', 'ROI'];
  headerRow(sh, 'A5:N5', dailyHead);
  headerRow(sh, 'P5:Z5', rollHead);
  headerRow(sh, 'AB5:AL5', monthHead);

  // ---- DAILY block -----------------------------------------------
  var dailyVals = days.map(function (d, i) {
    var r = firstRow + i;
    return [
      d, '', '', '', '', '', '',                               // A date, B-G inputs
      '=IF(C' + r + '=0,"",B' + r + '/C' + r + ')',            // H Cost/Lead
      '=IF(F' + r + '=0,"",B' + r + '/F' + r + ')',            // I Cost/Deal
      '=IF(C' + r + '=0,"",D' + r + '/C' + r + ')',            // J Lead→Appt
      '=IF(D' + r + '=0,"",E' + r + '/D' + r + ')',            // K Appt→Ctrct
      '=IF(E' + r + '=0,"",F' + r + '/E' + r + ')',            // L Ctrct→Close
      '=IF(C' + r + '=0,"",F' + r + '/C' + r + ')',            // M Lead→Deal
      '=IF(B' + r + '=0,"",G' + r + '/B' + r + ')'             // N ROI
    ];
  });
  sh.getRange(firstRow, 1, dailyVals.length, 14).setValues(dailyVals);

  // ---- WEEKLY block (SUMIFS over the daily date column) ----------
  var dCol = '$A$' + firstRow + ':$A$' + LR;
  var weeklyVals = weeks.map(function (w, i) {
    var r = firstRow + i;
    return [
      w,
      sumifsWeek('B', dCol, LR, r), sumifsWeek('C', dCol, LR, r),
      sumifsWeek('D', dCol, LR, r), sumifsWeek('E', dCol, LR, r),
      sumifsWeek('F', dCol, LR, r), sumifsWeek('G', dCol, LR, r),
      '=IF(R' + r + '=0,"",Q' + r + '/R' + r + ')',            // W Cost/Lead
      '=IF(U' + r + '=0,"",Q' + r + '/U' + r + ')',            // X Cost/Deal
      '=IF(R' + r + '=0,"",U' + r + '/R' + r + ')',            // Y Lead→Deal
      '=IF(Q' + r + '=0,"",V' + r + '/Q' + r + ')'             // Z ROI
    ];
  });
  sh.getRange(firstRow, 16, weeklyVals.length, 11).setValues(weeklyVals); // col P = 16

  // ---- MONTHLY block (SUMIFS: >= month start, < next month) ------
  var monthlyVals = months.map(function (m, i) {
    var r = firstRow + i;
    return [
      m,
      sumifsMonth('B', dCol, LR, r), sumifsMonth('C', dCol, LR, r),
      sumifsMonth('D', dCol, LR, r), sumifsMonth('E', dCol, LR, r),
      sumifsMonth('F', dCol, LR, r), sumifsMonth('G', dCol, LR, r),
      '=IF(AD' + r + '=0,"",AC' + r + '/AD' + r + ')',         // AI Cost/Lead
      '=IF(AG' + r + '=0,"",AC' + r + '/AG' + r + ')',         // AJ Cost/Deal
      '=IF(AD' + r + '=0,"",AG' + r + '/AD' + r + ')',         // AK Lead→Deal
      '=IF(AC' + r + '=0,"",AH' + r + '/AC' + r + ')'          // AL ROI
    ];
  });
  sh.getRange(firstRow, 28, monthlyVals.length, 11).setValues(monthlyVals); // col AB = 28

  // ---- Formatting -------------------------------------------------
  // Dates
  sh.getRange(firstRow, 1, days.length, 1).setNumberFormat('ddd  m/d');       // A
  sh.getRange(firstRow, 16, weeks.length, 1).setNumberFormat('m/d/yyyy');     // P
  sh.getRange(firstRow, 28, months.length, 1).setNumberFormat('mmm yyyy');    // AB

  // Currency columns
  fmt(sh, ['H', 'I'], firstRow, LR, '$#,##0');                 // daily cost/lead, cost/deal
  fmt(sh, ['B', 'G'], firstRow, LR, '$#,##0');                 // daily spend, revenue
  fmt(sh, ['Q', 'V', 'W', 'X'], firstRow, LRw, '$#,##0');      // weekly
  fmt(sh, ['AC', 'AH', 'AI', 'AJ'], firstRow, LRm, '$#,##0');  // monthly

  // Percent (conversion) columns
  fmt(sh, ['J', 'K', 'L', 'M'], firstRow, LR, '0.0%');         // daily
  fmt(sh, ['Y'], firstRow, LRw, '0.0%');                       // weekly Lead→Deal
  fmt(sh, ['AK'], firstRow, LRm, '0.0%');                      // monthly Lead→Deal

  // ROI as "3.8x"
  fmt(sh, ['N'], firstRow, LR, '0.0"x"');
  fmt(sh, ['Z'], firstRow, LRw, '0.0"x"');
  fmt(sh, ['AL'], firstRow, LRm, '0.0"x"');

  // Blue = manual entry (Spend..Revenue on the daily block)
  sh.getRange(firstRow, 2, days.length, 6).setBackground(C_INPUT_BG);

  // Cosmetics
  sh.setFrozenRows(5);
  sh.setColumnWidth(1, 95);
  sh.setColumnWidth(15, 24);   // O spacer
  sh.setColumnWidth(27, 24);   // AA spacer
  sh.getRange('A1:AL' + LR).setVerticalAlignment('middle');
  sh.getRange(firstRow, 16, weeks.length, 11).setBackground('#f1f8f4');   // faint green tint on rollups
  sh.getRange(firstRow, 28, months.length, 11).setBackground('#f1f8f4');
  if (sh.getMaxColumns() > needCols) sh.hideColumns(needCols + 1, sh.getMaxColumns() - needCols);
}

// ---- helpers ------------------------------------------------------
function sectionHeader(sh, a1, text) {
  sh.getRange(a1).merge().setValue(text)
    .setFontWeight('bold').setBackground(C_HEADER_BG).setFontColor(C_HEADER_FG)
    .setHorizontalAlignment('left');
}

function headerRow(sh, a1, values) {
  var rng = sh.getRange(a1);
  rng.setValues([values])
     .setFontWeight('bold').setBackground('#d9e1f2')
     .setWrap(true).setHorizontalAlignment('center');
}

function fmt(sh, cols, r1, r2, pattern) {
  cols.forEach(function (c) { sh.getRange(c + r1 + ':' + c + r2).setNumberFormat(pattern); });
}

function sumifsWeek(sumCol, dCol, LR, r) {
  return '=SUMIFS($' + sumCol + '$6:$' + sumCol + '$' + LR + ',' + dCol +
         ',">="&P' + r + ',' + dCol + ',"<="&P' + r + '+6)';
}

function sumifsMonth(sumCol, dCol, LR, r) {
  return '=SUMIFS($' + sumCol + '$6:$' + sumCol + '$' + LR + ',' + dCol +
         ',">="&AB' + r + ',' + dCol + ',"<"&EDATE(AB' + r + ',1))';
}

function eachDay(start, end) {
  var out = [], d = new Date(start);
  while (d <= end) { out.push(new Date(d)); d.setDate(d.getDate() + 1); }
  return out;
}

function eachWeekStart(start, end) {
  var out = [], d = new Date(start);
  var back = (d.getDay() + 6) % 7;           // shift to Monday on/before start
  d.setDate(d.getDate() - back);
  while (d <= end) { out.push(new Date(d)); d.setDate(d.getDate() + 7); }
  return out;
}

function eachMonthStart(start, end) {
  var out = [], d = new Date(start.getFullYear(), start.getMonth(), 1);
  while (d <= end) { out.push(new Date(d)); d.setMonth(d.getMonth() + 1); }
  return out;
}
