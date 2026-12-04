# Enquiry Follow-up Automation (Free-first Google Apps Script)

A reusable enquiry capture and follow-up system for businesses worldwide. It is designed to be sold as a customized setup service.

## What is included
- Public enquiry form with consent checkbox and basic spam protection.
- Google Sheets lead database.
- New-enquiry email notification to the business owner.
- Private dashboard protected by a generated admin token.
- Lead statuses: New, Contacted, Interested, Converted, Lost.
- Follow-up date tracking.
- Creates Gmail reply drafts for human review; it does not send sales messages automatically.
- Optional daily summary email with new leads and overdue follow-ups.
- Business name and notification email settings.

## Free-first requirements
A Google account, Google Apps Script, Google Sheets and Gmail. No paid API, API key, third-party automation subscription or external AI service is required. Google account quotas and product policies apply; this is not unlimited hosting or unlimited email.

## Install
1. Sign in to the Google account that will own the customer's automation.
2. Visit https://script.google.com/ and create a **New project**.
3. Rename the project, e.g. `Enquiry Follow-up - Demo`.
4. Replace the contents of the default `Code.gs` with the contents of this folder's `Code.gs`.
5. Add an HTML file named exactly `Index` and paste this folder's `Index.html`.
6. In the Apps Script function selector, choose `setupAutomation` and click **Run**.
7. Approve the Google permissions. This creates a Google Sheet and generates private/public tokens.
8. Open **Execution log**. Copy the **ADMIN TOKEN** and keep it private. The spreadsheet link and public form key are also shown.
9. Choose **Deploy → New deployment → Web app**.
10. Set **Execute as: Me** and access to **Anyone**. Deploy and authorize if prompted.
11. Open the deployed web app URL. Paste the admin token to unlock the dashboard.
12. Open **Settings & form link** to configure the business name and notification email, and copy the public enquiry form URL.
13. Submit a test enquiry using a separate email address. Confirm it appears in Sheets and the dashboard and that the owner receives a notification.

## Daily summaries
In the dashboard click **Enable daily summary** once and authorize if prompted. A time-driven trigger will send a daily summary around 8 AM in the Apps Script project's timezone. You can change the project timezone in **Project Settings**.

## Embedding the form
Use the public form URL as a normal link, or embed it on a website:

```html
<iframe src="YOUR_PUBLIC_FORM_URL" width="100%" height="760" style="border:0" title="Send an enquiry"></iframe>
```

## Customer handover / selling this
For each customer, create a separate Apps Script project under the customer's Google account where possible. Set their business name and notification email, deploy it under their ownership, and test it with them. Charge for setup/customization and optionally ongoing support. Do not share your own admin token or spreadsheet with customers.

## Security and responsible use
- The admin token is a password. Store it securely and never place it in the public form URL.
- The public form URL is intended to be public; anyone with it can submit a form. Do not use it for sensitive data.
- The form uses a honeypot, input validation and short duplicate throttling, but this is basic spam protection, not enterprise anti-abuse security.
- Do not collect sensitive personal data or payment card information.
- Obtain appropriate consent before contacting people. Follow the customer's local privacy, marketing and data-retention laws.
- Drafts are created in Gmail for a person to review and send. No automatic bulk email is sent.
- The script uses Google services under the deploying account and is subject to its quotas, account eligibility, and regional availability.
- Test each customer's setup and email permissions before going live.

## Current limitations
- No built-in AI model is used. Personalized draft text is template-based, avoiding paid AI services.
- No WhatsApp/SMS integration.
- This starter is a practical small-business product, not a compliance-certified CRM.
