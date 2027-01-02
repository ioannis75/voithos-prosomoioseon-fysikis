// node tests/form.test.js: τρέχει το forms/create-feedback-form.gs πάνω σε ψεύτικη Google Form.
const assert = require("node:assert"), fs = require("node:fs"), vm = require("node:vm"), path = require("node:path");
const root = path.join(__dirname, ".."), code = fs.readFileSync(path.join(root, "forms/create-feedback-form.gs"), "utf8");

function fakeForm(responses) {
  const form = { items: [], responses, deleted: 0 };
  const item = kind => () => {
    const it = { kind, required: false };
    for (const m of ["setTitle", "setHelpText", "setChoiceValues", "setRows", "setColumns", "setRequired", "setBounds", "setLabels", "showOtherOption"])
      it[m] = (...a) => { it[m.replace(/^set/, "").toLowerCase()] = a.length > 1 ? a : a[0]; return it; };
    form.items.push(it); return it;
  };
  for (const k of ["SectionHeader", "Checkbox", "MultipleChoice", "PageBreak", "Grid", "Scale", "ParagraphText", "Text"]) form[`add${k}Item`] = item(k);
  form.getItems = () => form.items.slice();
  form.deleteItem = it => { form.items.splice(form.items.indexOf(it), 1); form.deleted++; };
  form.getResponses = () => form.responses.map(t => ({ getTimestamp: () => new Date(t) }));
  form.deleteAllResponses = () => { form.responses = []; };
  form.setTitle = t => { form.title = t; }; form.setDescription = t => { form.description = t; }; form.setConfirmationMessage = t => { form.done = t; };
  form.getPublishedUrl = () => "https://example.test/form";
  return form;
}
function run(form) {
  const box = { FormApp: { openById: () => form }, Logger: { log() {} }, Date };
  vm.runInNewContext(code + "\n;this.update = updateFeedbackForm;", box); box.update(); return form;
}

const form = fakeForm(["2026-12-28T10:50:55Z"]); form.addTextItem().setTitle("παλιά ερώτηση"); run(form);
const asked = form.items.filter(i => !["SectionHeader", "PageBreak"].includes(i.kind));
assert.equal(form.deleted, 1); assert.equal(form.responses.length, 0);
assert.equal(asked.length, 14);
// Κλειστές και υποχρεωτικές όλες, εκτός από την τελευταία, που είναι η μόνη ελεύθερη.
const last = asked.pop();
assert.equal(last.kind, "ParagraphText"); assert.equal(last.required, false);
for (const i of asked) { assert.equal(i.required, true, i.title); assert(["Checkbox", "MultipleChoice", "Grid", "Scale"].includes(i.kind), i.title); }
assert.equal(new Set([...asked, last].map(i => i.title)).size, 14);
// Το docs/FEEDBACK.md γράφει τις ίδιες ερωτήσεις, επιλογές και γραμμές.
const doc = fs.readFileSync(path.join(root, "docs/FEEDBACK.md"), "utf8");
for (const i of [...asked, last]) for (const t of [i.title, ...(i.choicevalues || []), ...(i.rows || [])]) assert(doc.includes(t), `λείπει από το FEEDBACK.md: ${t}`);
// Με πραγματικές απαντήσεις δεν αγγίζει τίποτα.
const busy = fakeForm(["2026-12-28T10:50:55Z", "2027-01-20T09:00:00Z"]); busy.addTextItem();
assert.throws(() => run(busy), /1 απαντήσεις/); assert.equal(busy.items.length, 1); assert.equal(busy.responses.length, 2);
console.log("Η φόρμα είναι εντάξει: 13 κλειστές υποχρεωτικές ερωτήσεις και 1 προαιρετική.");
