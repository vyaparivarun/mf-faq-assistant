/**
 * Google Apps Script web app: the "hands" for the approval-gated actions.
 * It appends the weekly record to a Google Doc and creates a Gmail DRAFT (never sends).
 *
 * Setup (about 5 minutes):
 * 1. Create a Google Doc, e.g. "Groww Weekly Product Pulse - Log". Copy its id from the URL
 *    (the long string between /d/ and /edit).
 * 2. Go to https://script.google.com -> New project. Paste this whole file.
 * 3. Set DOC_ID and TOKEN below (TOKEN = any random password you choose).
 * 4. Deploy -> New deployment -> type "Web app" -> Execute as: Me -> Who has access: Anyone -> Deploy.
 *    Approve the Google permissions prompt (Docs + Gmail).
 * 5. Copy the Web app URL. In Streamlit secrets add:
 *      GOOGLE_WEBHOOK_URL = "https://script.google.com/macros/s/.../exec"
 *      GOOGLE_WEBHOOK_TOKEN = "<same TOKEN>"
 */
const DOC_ID = 'PASTE_YOUR_GOOGLE_DOC_ID';
const TOKEN = 'CHANGE_ME';
const DRAFT_TO = ''; // optional: e.g. 'you@gmail.com'. Empty = draft with no recipient.

function doPost(e) {
  const req = JSON.parse(e.postData.contents);
  if (req.token !== TOKEN) return json_({ ok: false, error: 'bad token' });

  if (req.action === 'append_doc') {
    const r = req.record;
    const body = DocumentApp.openById(DOC_ID).getBody();
    body.appendHorizontalRule();
    body.appendParagraph('Weekly Product Pulse - ' + r.date).setHeading(DocumentApp.ParagraphHeading.HEADING1);
    body.appendParagraph('Top themes: ' + r.top_themes.join(' | '));
    body.appendParagraph('Identified fee issue: ' + r.identified_fee_issue);
    body.appendParagraph('Weekly pulse').setHeading(DocumentApp.ParagraphHeading.HEADING2);
    r.weekly_pulse.replace(/\*\*/g, '').replace(/^## /gm, '').replace(/^_|_$/gm, '')
      .split('\n').forEach(function (line) { if (line.trim()) body.appendParagraph(line); });
    body.appendParagraph('Fee explanation').setHeading(DocumentApp.ParagraphHeading.HEADING2);
    r.explanation_bullets.forEach(function (b) { body.appendListItem(b); });
    body.appendParagraph('Sources').setHeading(DocumentApp.ParagraphHeading.HEADING2);
    r.source_links.forEach(function (s) { body.appendListItem(s).setLinkUrl(s); });
    return json_({ ok: true, doc_url: 'https://docs.google.com/document/d/' + DOC_ID + '/edit' });
  }

  if (req.action === 'create_draft') {
    const draft = GmailApp.createDraft(DRAFT_TO, req.subject, req.body);
    return json_({ ok: true, draft_id: draft.getId(), drafts_url: 'https://mail.google.com/mail/#drafts' });
  }
  return json_({ ok: false, error: 'unknown action' });
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
