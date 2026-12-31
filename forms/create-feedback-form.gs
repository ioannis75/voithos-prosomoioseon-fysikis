/**
 * Η φόρμα ανατροφοδότησης του Βοηθού Προσομοιώσεων Φυσικής (docs/FEEDBACK.md).
 *
 * Για να πάρει η υπάρχουσα φόρμα τις τελικές ερωτήσεις: script.google.com →
 * το έργο της φόρμας → επικόλληση όλου του αρχείου → Εκτέλεση της
 * updateFeedbackForm. Ο σύνδεσμος, το Sheet και οι ειδοποιήσεις μένουν ίδια.
 *
 * Για νέα φόρμα από την αρχή: createFeedbackForm. Οι σύνδεσμοι εμφανίζονται στο
 * «Αρχείο καταγραφής εκτέλεσης» και μπαίνουν στο metadata.toml.
 */
var FORM_ID = '12vA5zeYl7jzr4l4qeNd6ID7DS-5csmWw0vcsDL7wQk4';
var NOTIFY_TO = 'ioannis.theodonis@gmail.com';
var NOTIFY_CC = 'avelentz@gmail.com,alexisepe@gmail.com';
var SHEET_URL = 'https://docs.google.com/spreadsheets/d/12PJBnfKHHVKLZkKvAh45TxhiFK67jobLarIvFbz7phI/edit';

/** Οι ερωτήσεις. Όλες κλειστές και υποχρεωτικές, εκτός από την τελευταία. */
function buildItems(form) {
  var SCALE = ['1', '2', '3', '4', '5', 'Δεν ισχύει'];

  form.setTitle('Βοηθός Προσομοιώσεων Φυσικής: η γνώμη σας');
  form.setDescription(
    'Ευχαριστούμε που δοκιμάσατε τον βοηθό! Αξιολογούμε τον βοηθό, όχι εσάς. ' +
    'Η φόρμα παίρνει περίπου 3 λεπτά, είναι ανώνυμη και δεν χρειάζεται λογαριασμό. ' +
    'Τα συνολικά αποτελέσματα θα παρουσιαστούν στο συνέδριο ΕΝΕΦΕΤ 2027. ' +
    'Παρακαλούμε μη γράψετε στοιχεία μαθητών.'
  );
  form.setConfirmationMessage(
    'Ευχαριστούμε! Αν θέλετε να δούμε την προσομοίωση που φτιάξατε, ' +
    'στείλτε το αρχείο HTML στο ' + NOTIFY_TO + '.'
  );

  // Α. Για εσάς
  form.addSectionHeaderItem().setTitle('Α. Για εσάς');
  form.addCheckboxItem()
    .setTitle('Σε ποια βαθμίδα διδάσκετε;')
    .setChoiceValues(['Γυμνάσιο', 'Λύκειο', 'Πανεπιστήμιο', 'Είμαι φοιτητής/τρια σε πρακτική διδασκαλία'])
    .showOtherOption(true)
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Πόσο συχνά χρησιμοποιείτε εργαλεία τεχνητής νοημοσύνης;')
    .setChoiceValues(['Πρώτη φορά', 'Σπάνια', 'Μερικές φορές τον μήνα', 'Κάθε εβδομάδα', 'Καθημερινά'])
    .setRequired(true);

  // Β. Η δοκιμή
  form.addPageBreakItem().setTitle('Β. Η δοκιμή');
  form.addMultipleChoiceItem()
    .setTitle('Με ποιο εργαλείο τον δοκιμάσατε;')
    .setChoiceValues(['ChatGPT', 'Claude', 'Gemini', 'Copilot'])
    .showOtherOption(true)
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Δωρεάν ή συνδρομητικό πλάνο;')
    .setChoiceValues(['Δωρεάν', 'Συνδρομή', 'Δεν ξέρω'])
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Πόσες προσομοιώσεις φτιάξατε με τον βοηθό;')
    .setHelpText('Αν φτιάξατε πολλές, οι επόμενες ερωτήσεις αφορούν εκείνη που σας άρεσε περισσότερο.')
    .setChoiceValues(['Καμία που να λειτουργεί', '1', '2', '3 ή περισσότερες'])
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Σε ποιο θέμα;')
    .setChoiceValues([
      'Μηχανική',
      'Ηλεκτρισμός και μαγνητισμός',
      'Ταλαντώσεις, κύματα και οπτική',
      'Θερμότητα και αέρια',
      'Σύγχρονη φυσική'
    ])
    .showOtherOption(true)
    .setRequired(true);
  form.addGridItem()
    .setTitle('Ο βοηθός')
    .setHelpText('1 = καθόλου, 5 = απόλυτα')
    .setRows([
      'Κατάλαβε τις εκπαιδευτικές μου ανάγκες.',
      'Οι ερωτήσεις και οι προτάσεις του ήταν χρήσιμες.',
      'Έκανε σωστά τις αλλαγές που ζήτησα.'
    ])
    .setColumns(SCALE)
    .setRequired(true);
  form.addGridItem()
    .setTitle('Η προσομοίωση')
    .setHelpText('1 = καθόλου, 5 = απόλυτα')
    .setRows([
      'Η φυσική της είναι σωστή.',
      'Λειτουργεί χωρίς προβλήματα.',
      'Είναι κατάλληλη για την τάξη μου.',
      'Είναι χρήσιμη για το μάθημά μου.'
    ])
    .setColumns(SCALE)
    .setRequired(true);
  form.addCheckboxItem()
    .setTitle('Τι σας δυσκόλεψε;')
    .setChoiceValues([
      'Τίποτα',
      'Το ξεκίνημα: αντιγραφή και επικόλληση',
      'Έκανε πολλές ερωτήσεις',
      'Δεν έκανε αυτό που ζήτησα',
      'Λάθος στη φυσική',
      'Κάτι στην προσομοίωση δεν λειτουργούσε',
      'Το άνοιγμα ή το μοίρασμα του αρχείου',
      'Το όριο του δωρεάν πλάνου'
    ])
    .showOtherOption(true)
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Πήρατε και φύλλο εργασίας;')
    .setChoiceValues(['Ναι, και ήταν χρήσιμο', 'Ναι, αλλά θέλει δουλειά', 'Όχι, δεν το ήθελα', 'Όχι, δεν μου προτάθηκε'])
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Πόσος χρόνος χρειάστηκε για μια προσομοίωση που σας ικανοποιεί;')
    .setChoiceValues([
      'Έως 10 λεπτά',
      '10 έως 30 λεπτά',
      '30 λεπτά έως 1 ώρα',
      'Πάνω από 1 ώρα',
      'Δεν έφτασα σε τέτοια προσομοίωση'
    ])
    .setRequired(true);

  // Γ. Συνολικά
  form.addPageBreakItem().setTitle('Γ. Συνολικά');
  form.addMultipleChoiceItem()
    .setTitle('Σε σχέση με ένα AI χωρίς τον βοηθό, το αποτέλεσμα ήταν:')
    .setChoiceValues(['Καλύτερο', 'Περίπου το ίδιο', 'Χειρότερο', 'Δεν έχω δοκιμάσει χωρίς τον βοηθό'])
    .setRequired(true);
  form.addScaleItem()
    .setTitle('Θα τον προτείνατε σε συνάδελφο;')
    .setBounds(0, 10)
    .setLabels('Καθόλου', 'Σίγουρα')
    .setRequired(true);
  form.addParagraphTextItem()
    .setTitle('Τι άλλο θα θέλατε να αναφέρετε;')
    .setHelpText('Προαιρετικό. Για παράδειγμα, μια παρατήρηση για βελτίωση.');
}

/**
 * Βάζει τις τελικές ερωτήσεις στην υπάρχουσα φόρμα.
 * Σταματά αν υπάρχουν πραγματικές απαντήσεις: όσο μαζεύουμε στοιχεία,
 * οι ερωτήσεις δεν αλλάζουν. Επιτρέπει μόνο τις δοκιμαστικές, ως το TESTS_UNTIL.
 */
var TESTS_UNTIL = new Date('2026-12-30T23:59:59+02:00');

function updateFeedbackForm() {
  var form = FormApp.openById(FORM_ID);
  var real = form.getResponses().filter(function (r) { return r.getTimestamp() > TESTS_UNTIL; });
  if (real.length) {
    throw new Error('Η φόρμα έχει ' + real.length + ' απαντήσεις μετά τις 30/12/2026. Δεν άλλαξε τίποτα.');
  }
  form.deleteAllResponses();
  var items = form.getItems();
  while (items.length) form.deleteItem(items.pop());
  buildItems(form);
  Logger.log('OK: ' + form.getPublishedUrl());
  Logger.log('Στο Sheet μένει η παλιά δοκιμαστική γραμμή. Σβήστε τη με το χέρι: ' + SHEET_URL);
}

/** Νέα φόρμα από την αρχή, με δικό της Sheet. */
function createFeedbackForm() {
  var form = FormApp.create('Βοηθός Προσομοιώσεων Φυσικής: η γνώμη σας');
  form.setCollectEmail(false);
  form.setLimitOneResponsePerUser(false);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(true);
  form.setProgressBar(true);
  try { form.setRequireLogin(false); } catch (e) { /* μόνο σε λογαριασμούς Workspace */ }
  buildItems(form);

  var sheet = SpreadsheetApp.create('Βοηθός Προσομοιώσεων Φυσικής: απαντήσεις');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());
  if (typeof form.setPublished === 'function') form.setPublished(true);
  form.setAcceptingResponses(true);

  var url = form.getPublishedUrl();
  var shortUrl = url;
  try { shortUrl = form.shortenFormUrl(url); } catch (e) {}
  Logger.log('ΦΟΡΜΑ: ' + url);
  Logger.log('ΣΥΝΤΟΜΟΣ: ' + shortUrl);
  Logger.log('ΕΠΕΞΕΡΓΑΣΙΑ: ' + form.getEditUrl());
  Logger.log('ΑΠΑΝΤΗΣΕΙΣ: ' + sheet.getUrl());
}

/** Εγκαθιστά (μία φορά) την αυτόματη ειδοποίηση για κάθε νέα απάντηση. */
function installNotifications() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'notifyOnResponse') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('notifyOnResponse').forForm(FORM_ID).onFormSubmit().create();
  MailApp.sendEmail({
    to: NOTIFY_TO,
    cc: NOTIFY_CC,
    subject: 'Βοηθός Προσομοιώσεων: ενεργοποιήθηκαν οι ειδοποιήσεις της φόρμας',
    body: 'Από τώρα κάθε νέα απάντηση στη φόρμα της πιλοτικής θα στέλνεται αυτόματα με email ' +
      'στον Ιωάννη Θεοδώνη, με κοινοποίηση στον Θανάση Βελέντζα και στον Νίκο Αλέξη.\n\n' +
      'Όλες οι απαντήσεις: ' + SHEET_URL + '\nΣελίδα: https://ioannis75.github.io/voithos-prosomoioseon-fysikis/'
  });
  Logger.log('OK: trigger εγκαταστάθηκε, δοκιμαστικό email στάλθηκε');
}

/** Τρέχει αυτόματα σε κάθε απάντηση· στέλνει τις απαντήσεις με email. */
function notifyOnResponse(e) {
  var lines = e.response.getItemResponses().map(function (r) {
    var a = r.getResponse(), item = r.getItem();
    if (item.getType() === FormApp.ItemType.GRID) {
      var rows = item.asGridItem().getRows();
      a = a.map(function (x, i) { return (x || '—') + '  ' + rows[i]; }).join('\n  ');
    } else if (Array.isArray(a)) a = a.join(', ');
    return '• ' + item.getTitle() + '\n  ' + (a === '' || a === null ? '—' : a);
  });
  MailApp.sendEmail({
    to: NOTIFY_TO,
    cc: NOTIFY_CC,
    subject: 'Βοηθός Προσομοιώσεων: νέα απάντηση στη φόρμα',
    body: 'Νέα απάντηση στη φόρμα της πιλοτικής (' +
      Utilities.formatDate(e.response.getTimestamp(), 'Europe/Athens', 'dd/MM/yyyy HH:mm') + ').\n\n' +
      lines.join('\n\n') + '\n\nΌλες οι απαντήσεις: ' + SHEET_URL
  });
}
