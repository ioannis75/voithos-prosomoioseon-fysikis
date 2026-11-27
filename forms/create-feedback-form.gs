/**
 * Δημιουργεί τη φόρμα ανατροφοδότησης του Βοηθού Προσομοιώσεων Φυσικής
 * (docs/FEEDBACK.md) και ένα Google Sheet για τις απαντήσεις.
 *
 * Χρήση: script.google.com → Νέο έργο → επικόλληση → Εκτέλεση της
 * createFeedbackForm → έγκριση πρόσβασης. Οι σύνδεσμοι εμφανίζονται στο
 * «Αρχείο καταγραφής εκτέλεσης». Τον σύνδεσμο «ΦΟΡΜΑ» τον γράφετε στο
 * metadata.toml (feedback_form_url).
 */
function createFeedbackForm() {
  var form = FormApp.create('Βοηθός Προσομοιώσεων Φυσικής: η γνώμη σας');
  form.setDescription(
    'Ευχαριστούμε που δοκιμάσατε τον βοηθό! Αξιολογούμε τον βοηθό, όχι εσάς. ' +
    'Η φόρμα παίρνει περίπου 5 λεπτά, είναι ανώνυμη και δεν χρειάζεται λογαριασμό. ' +
    'Παρακαλούμε μη γράψετε στοιχεία μαθητών.'
  );
  form.setCollectEmail(false);
  form.setLimitOneResponsePerUser(false);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(true);
  form.setProgressBar(true);
  form.setConfirmationMessage(
    'Ευχαριστούμε! Αν θέλετε να μας στείλετε την προσομοίωση που φτιάξατε, ' +
    'στείλτε το αρχείο HTML στο ioannis.theodonis@gmail.com.'
  );
  try { form.setRequireLogin(false); } catch (e) { /* μόνο σε λογαριασμούς Workspace */ }

  // Α. Λίγα για εσάς
  form.addSectionHeaderItem().setTitle('Α. Λίγα για εσάς');
  form.addCheckboxItem()
    .setTitle('Σε ποια βαθμίδα διδάσκετε;')
    .setChoiceValues(['Γυμνάσιο', 'Λύκειο', 'Πανεπιστήμιο'])
    .showOtherOption(true)
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Πόσο συχνά χρησιμοποιείτε εργαλεία τεχνητής νοημοσύνης;')
    .setChoiceValues(['Πρώτη φορά', 'Σπάνια', 'Μερικές φορές τον μήνα', 'Κάθε εβδομάδα', 'Καθημερινά']);

  // Β. Η δοκιμή
  form.addPageBreakItem().setTitle('Β. Η δοκιμή');
  form.addMultipleChoiceItem()
    .setTitle('Με ποιο εργαλείο τον δοκιμάσατε;')
    .setChoiceValues(['ChatGPT', 'Claude', 'Gemini', 'Copilot', 'Τοπικό μοντέλο'])
    .showOtherOption(true)
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Δωρεάν ή συνδρομητικό πλάνο;')
    .setChoiceValues(['Δωρεάν', 'Συνδρομή', 'Δεν ξέρω']);
  form.addTextItem()
    .setTitle('Θέμα και τάξη της προσομοίωσης που φτιάξατε')
    .setHelpText('π.χ. Νόμος του Ohm, Γ΄ Γυμνασίου');
  form.addGridItem()
    .setTitle('Πόσο συμφωνείτε;')
    .setHelpText('1 = καθόλου, 5 = απόλυτα')
    .setRows([
      'Ο βοηθός κατάλαβε τις εκπαιδευτικές μου ανάγκες.',
      'Οι ερωτήσεις και οι προτάσεις του ήταν χρήσιμες.',
      'Το αποτέλεσμα ήταν επιστημονικά ορθό.',
      'Ήταν παιδαγωγικά κατάλληλο για την τάξη μου.',
      'Ανταποκρίθηκε στις αλλαγές που ζήτησα.'
    ])
    .setColumns(['1', '2', '3', '4', '5'])
    .setRequired(true);
  form.addParagraphTextItem()
    .setTitle('Βρήκατε λάθος στη φυσική ή στη λειτουργία; Περιγράψτε το.');
  form.addMultipleChoiceItem()
    .setTitle('Φύλλο εργασίας')
    .setChoiceValues(['Το πήρα και ήταν χρήσιμο', 'Το πήρα αλλά θέλει δουλειά', 'Δεν μου προτάθηκε', 'Δεν το ήθελα']);
  var nonNegative = FormApp.createTextValidation()
    .requireNumberGreaterThanOrEqualTo(0)
    .setHelpText('Γράψτε έναν αριθμό')
    .build();
  form.addTextItem()
    .setTitle('Περίπου πόσα λεπτά χρειάστηκαν μέχρι ένα αποτέλεσμα που θα χρησιμοποιούσατε;')
    .setValidation(nonNegative);
  form.addTextItem()
    .setTitle('Περίπου πόσα μηνύματα στείλατε;')
    .setValidation(nonNegative);

  // Γ. Η εκπαιδευτική αξία
  form.addPageBreakItem().setTitle('Γ. Η εκπαιδευτική αξία');
  form.addMultipleChoiceItem()
    .setTitle('Θα χρησιμοποιούσατε αυτή την προσομοίωση στην τάξη σας;')
    .setChoiceValues(['Ναι, όπως είναι', 'Ναι, με μικρές αλλαγές', 'Όχι'])
    .setRequired(true);
  form.addMultipleChoiceItem()
    .setTitle('Χωρίς τον βοηθό, τι θα κάνατε για το ίδιο μάθημα;')
    .setChoiceValues([
      'Έτοιμη προσομοίωση (π.χ. PhET)',
      'Θα τη ζητούσα μόνος/η από ένα AI',
      'Πραγματικό πείραμα',
      'Τίποτα από αυτά'
    ])
    .showOtherOption(true);
  form.addParagraphTextItem()
    .setTitle('Σε τι σας βοήθησε περισσότερο και τι σας έλειψε;');
  form.addScaleItem()
    .setTitle('Θα τον προτείνατε σε συνάδελφο;')
    .setBounds(0, 10)
    .setLabels('Καθόλου', 'Σίγουρα');

  // Δ. Πινακοθήκη και επικοινωνία (προαιρετικά)
  form.addPageBreakItem()
    .setTitle('Δ. Πινακοθήκη και επικοινωνία (προαιρετικά)')
    .setHelpText('Οι προσομοιώσεις της πινακοθήκης μοιράζονται με άδεια CC BY 4.0 και ελέγχονται πριν δημοσιευτούν.');
  form.addTextItem()
    .setTitle('Σύνδεσμος για την προσομοίωσή σας')
    .setHelpText('π.χ. αρχείο στο Google Drive με «Οποιοσδήποτε έχει τον σύνδεσμο». Μπορείτε επίσης να στείλετε το HTML με email.');
  form.addMultipleChoiceItem()
    .setTitle('Να μπει η προσομοίωσή σας στην πινακοθήκη της σελίδας;')
    .setChoiceValues(['Ναι, με το όνομά μου', 'Ναι, ανώνυμα', 'Όχι']);
  form.addTextItem()
    .setTitle('Αν ναι, με το όνομά σας: πώς να εμφανίζεται;');
  form.addTextItem()
    .setTitle('Email, αν θέλετε να επικοινωνήσουμε μαζί σας')
    .setHelpText('Π.χ. για να συμμετάσχετε στη σύγκριση «με και χωρίς βοηθό».');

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

/** Διορθώνει το μήνυμα επιβεβαίωσης της ήδη δημιουργημένης φόρμας. */
function updateConfirmationMessage() {
  FormApp.openById('12vA5zeYl7jzr4l4qeNd6ID7DS-5csmWw0vcsDL7wQk4').setConfirmationMessage(
    'Ευχαριστούμε! Αν θέλετε να μας στείλετε την προσομοίωση που φτιάξατε, ' +
    'στείλτε το αρχείο HTML στο ioannis.theodonis@gmail.com.'
  );
  Logger.log('OK: ' + FormApp.openById('12vA5zeYl7jzr4l4qeNd6ID7DS-5csmWw0vcsDL7wQk4').getConfirmationMessage());
}

var FORM_ID = '12vA5zeYl7jzr4l4qeNd6ID7DS-5csmWw0vcsDL7wQk4';
var NOTIFY_TO = 'ioannis.theodonis@gmail.com';
var NOTIFY_CC = 'avelentz@gmail.com,alexisepe@gmail.com';
var SHEET_URL = 'https://docs.google.com/spreadsheets/d/12PJBnfKHHVKLZkKvAh45TxhiFK67jobLarIvFbz7phI/edit';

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
    var a = r.getResponse();
    if (Array.isArray(a)) a = a.map(function (x) { return Array.isArray(x) ? x.join(', ') : x; }).join(' | ');
    return '• ' + r.getItem().getTitle() + '\n  ' + (a === '' || a === null ? '—' : a);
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
