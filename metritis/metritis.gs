/**
 * Μετρητής επισκέψεων για όσα sites θέλετε, σε ένα ιδιωτικό Google Sheet. Οδηγίες: metritis/README.md
 *
 * Καρτέλα «Sites»: ένα site ανά γραμμή. Μετρούν μόνο όσα ονόματα γράφετε εκεί.
 * Κάθε site έχει δική του καρτέλα: μία γραμμή ανά ημέρα, μία στήλη για κάθε λέξη που στέλνει η σελίδα.
 * Γράφει μόνο πλήθη: όχι ώρα, IP, browser ή άλλο στοιχείο επισκέπτη. Δεν απαντά ποτέ με αριθμούς.
 *
 * Η επόμενη γραμμή ζητά άδεια μόνο για αυτό το Sheet και για κανένα άλλο αρχείο σας.
 * @OnlyCurrentDoc
 */
var FIRST_SITES = ['voithos-prosomoioseon-fysikis', 'llm-hacker-diy'];
var VISITS = 'επισκέψεις';
var MAX_COLUMNS = 20;

/** Η σελίδα στέλνει «site|λέξη», π.χ. «llm-hacker-diy|επισκέψεις». Ό,τι άλλο αγνοείται. */
function doPost(e) {
  var m = /^([A-Za-z0-9._-]{1,60})\|([A-Za-zΆ-ώ0-9\/][A-Za-zΆ-ώ0-9 .\/_-]{0,23})$/
    .exec(String((e && e.postData && e.postData.contents) || ''));
  if (m) {
    var lock = LockService.getScriptLock();
    if (lock.tryLock(15000)) {
      try { count(SpreadsheetApp.getActive(), m[1], m[2]); } finally { lock.releaseLock(); }
    }
  }
  return ContentService.createTextOutput('');
}

function doGet() {
  return ContentService.createTextOutput('');
}

/** Φτιάχνει την καρτέλα «Sites». Τρέχει και μόνη της, στην πρώτη επίσκεψη. */
function setup() {
  var book = SpreadsheetApp.getActive(), list = book.getSheetByName('Sites');
  if (!list) {
    list = book.insertSheet('Sites', 0);
    header(list, ['Site', 'Επισκέψεις', 'Τελευταία ημέρα', 'Εκείνη την ημέρα']);
    FIRST_SITES.forEach(function (name, i) { list.getRange(i + 2, 1).setValue(name); });
  }
  return list;
}

function count(book, site, word) {
  var list = book.getSheetByName('Sites') || setup();
  var names = list.getRange(2, 1, Math.max(list.getLastRow() - 1, 1), 1).getDisplayValues()
    .map(function (r) { return r[0].trim(); });
  var at = names.indexOf(site) + 2;
  if (at < 2) return;

  var sheet = book.getSheetByName(site);
  if (!sheet) {
    sheet = book.insertSheet(site, book.getNumSheets());
    header(sheet, ['Ημέρα', VISITS]);
    sheet.getRange(2, 1, 1, 2).setValues([['Σύνολο', 0]]).setFontWeight('bold');
    sheet.setFrozenRows(2);
  }
  // Γραμμή 1: λέξεις. Γραμμή 2: σύνολα. Από τη γραμμή 3: ημέρες, η πιο πρόσφατη πρώτη.
  var titles = sheet.getRange(1, 1, 1, sheet.getLastColumn()).getDisplayValues()[0];
  var column = titles.indexOf(word, 1) + 1;
  if (!column) {
    if (titles.length >= MAX_COLUMNS) return;
    column = titles.length + 1;
    sheet.getRange(1, column).setNumberFormat('@').setValue(word).setFontWeight('bold');
  }
  var today = Utilities.formatDate(new Date(), 'Europe/Athens', 'yyyy-MM-dd');
  if (sheet.getRange(3, 1).getDisplayValue() !== today) {
    sheet.insertRowAfter(2);
    sheet.getRange(3, 1, 1, MAX_COLUMNS).setFontWeight('normal');
    sheet.getRange(3, 1).setNumberFormat('@').setValue(today);
  }
  plusOne(sheet, 2, column);
  var now = plusOne(sheet, 3, column);
  if (word === VISITS) {
    plusOne(list, at, 2);
    list.getRange(at, 3).setNumberFormat('@').setValue(today);
    list.getRange(at, 4).setValue(now);
  }
}

function plusOne(sheet, row, column) {
  var cell = sheet.getRange(row, column), n = Number(cell.getValue()) + 1;
  cell.setValue(n);
  return n;
}

function header(sheet, titles) {
  sheet.getRange(1, 1, 1, titles.length).setValues([titles]).setFontWeight('bold');
  sheet.setFrozenRows(1);
}
