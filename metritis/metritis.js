// Μετρητής επισκέψεων χωρίς cookies. Μία γραμμή σε όποια σελίδα θέλετε:
//   <script src="metritis.js" data-counter="https://script.google.com/macros/s/…/exec"></script>
// Στέλνει μόνο «site|λέξη» σε ιδιωτικό Google Sheet (metritis.gs). Προαιρετικά:
//   data-site="όνομα"      αλλιώς το όνομα του αποθετηρίου στο github.io, ή το domain
//   data-root="./"         επίσκεψη που έρχεται μέσα από αυτόν τον φάκελο δεν μετρά ξανά
//   data-count="λέξη"      σε οποιοδήποτε κουμπί ή σύνδεσμο: μετρά και τα κλικ του
// Για να μη μετρούν οι δικές σας επισκέψεις σε αυτόν τον browser, ανοίξτε μία φορά τη σελίδα με #ego στο τέλος.
(() => {
  const me = document.currentScript, url = me.dataset.counter, github = location.hostname.endsWith(".github.io");
  const repo = github ? location.pathname.split("/")[1] : "", site = me.dataset.site || repo || location.hostname;
  const root = new URL(me.dataset.root || (repo ? `/${repo}/` : "/"), location.href).href;
  let own = false;
  try {
    if (location.hash === "#ego") localStorage.setItem("metritis-ego", "1");
    own = localStorage.getItem("metritis-ego") === "1";
  } catch {}
  const send = word => {
    if (!url || own || navigator.webdriver) return;
    fetch(url, { method: "POST", mode: "no-cors", credentials: "omit", referrerPolicy: "no-referrer", keepalive: true, body: `${site}|${word}` }).catch(() => {});
  };
  const entry = performance.getEntriesByType("navigation")[0];
  if ((!entry || entry.type === "navigate") && !document.referrer.startsWith(root)) send("επισκέψεις");
  document.addEventListener("click", e => {
    const el = e.target.closest("[data-count]");
    if (el) send(el.dataset.count);
  }, true);
})();
