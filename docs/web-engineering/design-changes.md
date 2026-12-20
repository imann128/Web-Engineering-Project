# Changes since the design stage (A02)

The implementation follows the A02 design: same sitemap, the same palette (Night Bordeaux #5B0015, Ivory #F7F2E0, Cool Horizon #80AEE8, Horizon Ink #2F5F8F), the same fonts (Lora, Inter, IBM Plex Mono) and the same layouts. The prototype's stylesheet was ported into `frontend/src/styles/modelguard.css`, so the components look the same. Differences and the reasons for them:

| A02 design | Implementation | Reason |
|---|---|---|
| Sign-in page has a "Sign in as (prototype role)" picker and accepts any password of 6+ characters | Real email and password; the role comes from the account | The prototype faked roles; the real system must not let users choose their own role |
| Account menu has "Switch role" and "Reset demo data" | Removed; account menu has Security (MFA), Public website and Sign out | Both only made sense for the prototype's browser-stored demo data |
| Profile dialog with display name and notification preferences | Not built; a Security page for two-factor sign-in was added instead | Notification preferences need email delivery (future work); MFA was higher value |
| "Remember me" checkbox on sign-in | Removed | Sessions already last 8 hours; a long-lived token would weaken security |
| Admin "Add user" form had no password | Admin sets an initial password (8+ characters) | The server needs an initial credential; there is no email to send an invite link |
| Model inventory columns | Same columns; added a Sort control | Sorting is one of the database-driven features |
| Findings page | Added an "Only mine" filter and an Assign-to choice when recording a finding from a model | Lets an owner or validator see only their own work without scrolling the whole portfolio |
| Monitoring chart | Draws the real threshold in effect for that model (model setting or system default) and marks breaching points; MRM Committee can set a per-model threshold | Backend already supports per-model thresholds |
| Documents tab showed sample files | Real upload and download, with allowed types and a 10 MB limit shown | Real feature |
| Prototype used some inline `style=""` attributes | Moved to named CSS classes; the only inline styles left are data-driven sizes (tier bar widths) | Course requirement for external CSS |
| Contact form message stored only in the browser | Stored in the database and listed for Admins | Second dynamic feature for the public site |
