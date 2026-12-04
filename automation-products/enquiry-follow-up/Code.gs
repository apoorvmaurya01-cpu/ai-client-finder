const APP = {
  SHEET_NAME: "Leads",
  HEADERS: ["Lead ID","Created At","Name","Email","Phone","Company","Service Needed","Message","Source","Status","Next Follow-up","Last Contacted","Notes","Consent","Country"]
};

function setupAutomation() {
  const props = PropertiesService.getScriptProperties();
  const existing = props.getProperty("SHEET_ID");
  if (existing) {
    Logger.log("Automation is already set up. Open your existing dashboard: " + SpreadsheetApp.openById(existing).getUrl());
    Logger.log("If you lost your admin token, run resetAdminToken() and copy the new token from the execution log.");
    return;
  }
  const ss = SpreadsheetApp.create("Enquiry Follow-up CRM");
  const sheet = ss.getActiveSheet();
  sheet.setName(APP.SHEET_NAME);
  sheet.getRange(1,1,1,APP.HEADERS.length).setValues([APP.HEADERS]).setFontWeight("bold");
  sheet.setFrozenRows(1);
  sheet.autoResizeColumns(1, APP.HEADERS.length);
  const adminToken = randomToken_();
  const publicKey = randomToken_();
  const ownerEmail = Session.getEffectiveUser().getEmail() || "";
  props.setProperties({
    SHEET_ID: ss.getId(),
    ADMIN_TOKEN: adminToken,
    PUBLIC_KEY: publicKey,
    OWNER_EMAIL: ownerEmail,
    BUSINESS_NAME: "Your Business",
    TIME_ZONE: Session.getScriptTimeZone()
  });
  Logger.log("SETUP COMPLETE");
  Logger.log("Spreadsheet: " + ss.getUrl());
  Logger.log("ADMIN TOKEN (keep private): " + adminToken);
  Logger.log("PUBLIC FORM KEY (safe to embed in your form URL): " + publicKey);
  Logger.log("Next: Deploy > New deployment > Web app; execute as Me; access Anyone.");
}

function resetAdminToken() {
  const token = randomToken_();
  PropertiesService.getScriptProperties().setProperty("ADMIN_TOKEN", token);
  Logger.log("New admin token (keep private): " + token);
}

function doGet(e) {
  const view = e && e.parameter && e.parameter.view === "capture" ? "capture" : "dashboard";
  const template = HtmlService.createTemplateFromFile("Index");
  template.page = view;
  template.formKey = (e && e.parameter && e.parameter.key) || "";
  return template.evaluate()
    .setTitle(view === "capture" ? "Send an Enquiry" : "Enquiry Follow-up")
    .addMetaTag("viewport", "width=device-width, initial-scale=1");
}

function submitLead(payload, publicKey) {
  const props = PropertiesService.getScriptProperties();
  if (!publicKey || publicKey !== props.getProperty("PUBLIC_KEY")) throw new Error("This enquiry form is not configured correctly.");
  payload = payload || {};
  if (String(payload.website || "").trim()) throw new Error("Submission could not be accepted.");
  const name = clean_(payload.name, 120);
  const email = clean_(payload.email, 180).toLowerCase();
  const message = clean_(payload.message, 3000);
  if (!name || !message || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new Error("Please enter your name, a valid email and a short message.");
  if (payload.consent !== true) throw new Error("Please confirm that the business may contact you about this enquiry.");
  const cache = CacheService.getScriptCache();
  const digest = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, email + "|" + new Date().toDateString());
  const cacheKey = "lead_" + Utilities.base64EncodeWebSafe(digest).slice(0,32);
  if (cache.get(cacheKey)) throw new Error("We have already received an enquiry from this email recently. Please wait before trying again.");
  cache.put(cacheKey, "1", 60);
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  let leadId;
  try {
    const sheet = getSheet_();
    leadId = Utilities.getUuid();
    const row = [
      leadId, new Date(), name, email, clean_(payload.phone,80), clean_(payload.company,160),
      clean_(payload.service,160), message, clean_(payload.source || "Website form",120),
      "New", "", "", "", "Yes", clean_(payload.country,100)
    ];
    sheet.appendRow(row);
  } finally {
    lock.releaseLock();
  }
  const business = props.getProperty("BUSINESS_NAME") || "Your Business";
  const owner = props.getProperty("OWNER_EMAIL");
  if (owner) {
    try {
      MailApp.sendEmail({
        to: owner,
        subject: "New enquiry for " + business + ": " + name,
        body: "A new enquiry has arrived.\n\nName: " + name + "\nEmail: " + email + "\nPhone: " + clean_(payload.phone,80) + "\nCompany: " + clean_(payload.company,160) + "\nService: " + clean_(payload.service,160) + "\nCountry: " + clean_(payload.country,100) + "\n\nMessage:\n" + message + "\n\nOpen your Enquiry Follow-up dashboard to review and reply."
      });
    } catch (err) {
      console.error("Lead saved, but notification email failed: " + err.message);
    }
  }
  return { ok: true, message: "Thanks. Your enquiry has been received.", leadId: leadId };
}

function getDashboardData(adminToken) {
  requireAdmin_(adminToken);
  const sheet = getSheet_();
  const values = sheet.getDataRange().getValues();
  const leads = values.slice(1).filter(r => r[0]).map(r => ({
    id: String(r[0]), createdAt: r[1] instanceof Date ? r[1].toISOString() : String(r[1]),
    name: String(r[2] || ""), email: String(r[3] || ""), phone: String(r[4] || ""),
    company: String(r[5] || ""), service: String(r[6] || ""), message: String(r[7] || ""),
    source: String(r[8] || ""), status: String(r[9] || "New"),
    nextFollowUp: r[10] instanceof Date ? Utilities.formatDate(r[10], Session.getScriptTimeZone(), "yyyy-MM-dd") : String(r[10] || ""),
    lastContacted: r[11] instanceof Date ? r[11].toISOString() : String(r[11] || ""),
    notes: String(r[12] || ""), country: String(r[14] || "")
  })).reverse();
  const props = PropertiesService.getScriptProperties();
  return {
    leads: leads,
    settings: {
      businessName: props.getProperty("BUSINESS_NAME") || "",
      ownerEmail: props.getProperty("OWNER_EMAIL") || "",
      timeZone: props.getProperty("TIME_ZONE") || Session.getScriptTimeZone()
    },
    embedUrl: ScriptApp.getService().getUrl() ? ScriptApp.getService().getUrl() + "?view=capture&key=" + encodeURIComponent(props.getProperty("PUBLIC_KEY") || "") : ""
  };
}

function updateLead(adminToken, leadId, changes) {
  requireAdmin_(adminToken);
  const allowed = ["New","Contacted","Interested","Converted","Lost"];
  changes = changes || {};
  if (changes.status && allowed.indexOf(changes.status) === -1) throw new Error("Invalid lead status.");
  const sheet = getSheet_();
  const values = sheet.getDataRange().getValues();
  for (let i=1; i<values.length; i++) {
    if (String(values[i][0]) === String(leadId)) {
      if (changes.status) sheet.getRange(i+1,10).setValue(changes.status);
      if (changes.nextFollowUp !== undefined) sheet.getRange(i+1,11).setValue(changes.nextFollowUp ? new Date(changes.nextFollowUp + "T12:00:00") : "");
      if (changes.notes !== undefined) sheet.getRange(i+1,13).setValue(clean_(changes.notes,2000));
      if (changes.status === "Contacted") sheet.getRange(i+1,12).setValue(new Date());
      return {ok:true};
    }
  }
  throw new Error("Lead not found.");
}

function createFollowUpDraft(adminToken, leadId, customNote) {
  requireAdmin_(adminToken);
  const sheet = getSheet_();
  const rows = sheet.getDataRange().getValues();
  for (let i=1; i<rows.length; i++) {
    const r = rows[i];
    if (String(r[0]) !== String(leadId)) continue;
    const business = PropertiesService.getScriptProperties().getProperty("BUSINESS_NAME") || "our team";
    const subject = "Following up on your enquiry to " + business;
    const body = "Hi " + String(r[2] || "there") + ",\n\nThank you for contacting " + business + " about " + String(r[6] || "your enquiry") + ".\n\n" + (clean_(customNote,1000) || "I wanted to follow up and see if you have any questions or if there is anything else we can help with.") + "\n\nBest regards,\n" + business;
    GmailApp.createDraft(String(r[3]), subject, body);
    sheet.getRange(i+1,13).setValue((String(r[12] || "") + "\nFollow-up draft created " + new Date().toISOString()).trim());
    return {ok:true, message:"Draft created in the connected Gmail account. Review it before sending."};
  }
  throw new Error("Lead not found.");
}

function saveSettings(adminToken, settings) {
  requireAdmin_(adminToken);
  settings = settings || {};
  const email = clean_(settings.ownerEmail,180);
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new Error("Enter a valid notification email.");
  const props = PropertiesService.getScriptProperties();
  props.setProperty("BUSINESS_NAME", clean_(settings.businessName,120) || "Your Business");
  props.setProperty("OWNER_EMAIL", email);
  return {ok:true};
}

function installDailySummary(adminToken) {
  requireAdmin_(adminToken);
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === "sendDailySummary").forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger("sendDailySummary").timeBased().everyDays(1).atHour(8).create();
  return {ok:true, message:"Daily summary scheduled for approximately 8 AM in the Apps Script project time zone."};
}

function sendDailySummary() {
  const props = PropertiesService.getScriptProperties();
  const owner = props.getProperty("OWNER_EMAIL");
  if (!owner) return;
  const sheet = getSheet_();
  const rows = sheet.getDataRange().getValues().slice(1).filter(r => r[0]);
  const now = new Date();
  const open = rows.filter(r => ["New","Contacted","Interested"].indexOf(String(r[9])) >= 0);
  const overdue = open.filter(r => r[10] && new Date(r[10]) < now);
  const recent = rows.filter(r => r[1] instanceof Date && now - r[1] < 24*60*60*1000);
  const business = props.getProperty("BUSINESS_NAME") || "Your Business";
  const lines = ["Daily enquiry summary for " + business, "", "New enquiries in the last 24 hours: " + recent.length, "Open leads: " + open.length, "Overdue follow-ups: " + overdue.length, ""];
  overdue.slice(0,20).forEach(r => lines.push("- " + r[2] + " (" + r[3] + ") — due " + r[10]));
  if (overdue.length) lines.push("", "Please review your dashboard and contact customers appropriately.");
  MailApp.sendEmail(owner, "Daily enquiry summary — " + business, lines.join("\n"));
}

function getSheet_() {
  const id = PropertiesService.getScriptProperties().getProperty("SHEET_ID");
  if (!id) throw new Error("Run setupAutomation() once from the Apps Script editor first.");
  return SpreadsheetApp.openById(id).getSheetByName(APP.SHEET_NAME);
}
function requireAdmin_(token) {
  const expected = PropertiesService.getScriptProperties().getProperty("ADMIN_TOKEN");
  if (!expected || !token || token !== expected) throw new Error("Admin access denied. Check your private admin token.");
}
function randomToken_() {
  return Utilities.getUuid().replace(/-/g,"") + Utilities.getUuid().replace(/-/g,"");
}
function clean_(value, max) {
  return String(value == null ? "" : value).replace(/[<>\u0000-\u001F]/g," ").trim().slice(0,max);
}
