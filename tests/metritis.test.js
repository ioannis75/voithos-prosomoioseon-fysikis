// node tests/metritis.test.js: τρέχει το metritis/metritis.gs πάνω σε ψεύτικο Google Sheet.
const assert = require("node:assert"), fs = require("node:fs"), vm = require("node:vm"), path = require("node:path");
const code = fs.readFileSync(path.join(__dirname, "../metritis/metritis.gs"), "utf8");

function fakeSheet(name) {
  const rows = [], put = (r, c, x) => { while (rows.length < r) rows.push([]); rows[r - 1][c - 1] = x; };
  const get = (r, c) => (rows[r - 1] || [])[c - 1] ?? "";
  const range = (r, c, h = 1, w = 1) => {
    assert(r >= 1 && c >= 1, `θέση ${r},${c}`);
    const me = {
      setValues: v => { assert.equal(v.length, h); v.forEach((line, i) => { assert.equal(line.length, w); line.forEach((x, j) => put(r + i, c + j, x)); }); return me; },
      setValue: x => { put(r, c, x); return me; },
      getValue: () => get(r, c), getDisplayValue: () => String(get(r, c)),
      getDisplayValues: () => Array.from({ length: h }, (_, i) => Array.from({ length: w }, (_, j) => String(get(r + i, c + j)))),
      setFontWeight: () => me, setNumberFormat: () => me,
    };
    return me;
  };
  return { name, rows, getRange: range, getLastRow: () => rows.length, getLastColumn: () => Math.max(...rows.map(x => x.length)), setFrozenRows() {}, insertRowAfter: n => rows.splice(n, 0, []) };
}
const sheets = [], book = {
  getSheetByName: n => sheets.find(s => s.name === n) || null, getNumSheets: () => sheets.length,
  insertSheet: (n, i) => { const s = fakeSheet(n); sheets.splice(i, 0, s); return s; },
};
let day = "2027-01-02", locked = 0;
const box = {
  SpreadsheetApp: { getActive: () => book },
  LockService: { getScriptLock: () => ({ tryLock: () => { locked++; return true; }, releaseLock: () => { locked--; } }) },
  ContentService: { createTextOutput: text => ({ text }) },
  Utilities: { formatDate: (d, zone) => { assert.equal(zone, "Europe/Athens"); return day; } },
};
vm.runInNewContext(code + "\n;this.post = doPost; this.get = doGet;", box);
const hit = text => box.post({ postData: { contents: text } }), A = "voithos-prosomoioseon-fysikis", B = "llm-hacker-diy";

for (const w of ["επισκέψεις", "επισκέψεις", "ChatGPT", "/ph"]) hit(`${A}|${w}`);
hit(`${B}|επισκέψεις`);
day = "2027-01-03";
for (const w of ["επισκέψεις", "φόρμα", "ChatGPT"]) hit(`${A}|${w}`);

const all = () => JSON.stringify(sheets.map(s => [s.name, s.rows])), a = book.getSheetByName(A), list = book.getSheetByName("Sites");
assert.deepEqual(sheets.map(s => s.name), ["Sites", A, B]);
assert.deepEqual(a.rows[0], ["Ημέρα", "επισκέψεις", "ChatGPT", "/ph", "φόρμα"]);
assert.deepEqual([...a.rows[1]], ["Σύνολο", 3, 2, 1, 1]);
assert.deepEqual([a.rows[2][0], a.rows[2][1], a.rows[2][2], a.rows[2][4]], ["2027-01-03", 1, 1, 1]);
assert.deepEqual([a.rows[3][0], a.rows[3][1], a.rows[3][3]], ["2027-01-02", 2, 1]); assert.equal(a.rows.length, 4);
assert.deepEqual([...list.rows[1]], [A, 3, "2027-01-03", 1]); assert.deepEqual([...list.rows[2]], [B, 1, "2027-01-02", 1]);

// Ξένα ονόματα, τύποι, μεγάλα κείμενα και οι δικοί μας τίτλοι δεν αλλάζουν τίποτα. Καμία απάντηση δεν δίνει αριθμούς.
const before = all();
for (const e of [undefined, {}, { postData: {} }]) assert.equal(box.post(e).text, "");
for (const t of ["", "x", "xeno-site|επισκέψεις", `${A}|=IMPORTXML(1)`, `${A}|+1`, `${A}|-1`, `${A}|`, `${A}|a|b`, `${A}|${"x".repeat(25)}`, "Sites|x", "x".repeat(1e5)]) assert.equal(hit(t).text, "", t);
assert.equal(all(), before); assert.equal(box.get().text, "");
hit(`${A}|Ημέρα`); assert.equal(a.rows[1][0], "Σύνολο"); assert.equal(a.rows[2][0], "2027-01-03");
for (let i = 0; i < 40; i++) hit(`${B}|w${i}`);
assert(book.getSheetByName(B).rows[0].length <= 20);
// Νέο site: αρκεί να γραφτεί το όνομά του στην καρτέλα «Sites».
list.getRange(4, 1).setValue("bits-to-qubits"); hit("bits-to-qubits|επισκέψεις");
assert.equal(book.getSheetByName("bits-to-qubits").rows[1][1], 1); assert.equal(list.rows[3][1], 1); assert.equal(locked, 0);
console.log("Ο μετρητής είναι εντάξει: μία καρτέλα ανά site, μία γραμμή ανά ημέρα, σωστά σύνολα.");
