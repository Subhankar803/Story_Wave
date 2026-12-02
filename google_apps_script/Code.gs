/**
 * Story Wave — Email OTP Sender for Google Apps Script (script.google.com)
 *
 * Deploy as Web App:
 *   Execute as: Me
 *   Who has access: Anyone
 *
 * Optional Security:
 *   In Project Settings -> Script Properties, add:
 *     OTP_WEBHOOK_SECRET = <same secret you set in Railway Variables>
 */

function doPost(e) {
  try {
    var payload = JSON.parse((e && e.postData && e.postData.contents) || "{}");
    var props = PropertiesService.getScriptProperties();
    var expectedSecret = props.getProperty("OTP_WEBHOOK_SECRET") || "";

    if (expectedSecret && payload.secret !== expectedSecret) {
      return jsonResponse({ ok: false, error: "Unauthorized webhook request" });
    }

    var email = String(payload.email || "").trim();
    var otp = String(payload.otp || "").trim();
    var purpose = String(payload.purpose || "login").toLowerCase();
    var name = String(payload.name || "Writer").trim();

    if (!email || !otp) {
      return jsonResponse({ ok: false, error: "Missing email or otp" });
    }

    var actionText = purpose === "register" ? "Verify Your Account" : "Sign-In Verification";
    var subject = "Story Wave — Your 6-Digit OTP (" + otp + ")";

    var plainBody =
      "Hello " + name + ",\n\n" +
      "Your Story Wave " + actionText + " code is: " + otp + "\n\n" +
      "This code will expire in 10 minutes. Do not share it with anyone.\n\n" +
      "— Story Wave Team";

    var htmlBody =
      '<div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;background:#0f172a;color:#e2e8f0;border-radius:14px;border:1px solid #1e293b;">' +
        '<h2 style="margin:0 0 8px;color:#2dd4bf;font-size:20px;">Story Wave</h2>' +
        '<p style="margin:0 0 18px;color:#94a3b8;font-size:14px;">' + actionText + '</p>' +
        '<p style="font-size:15px;line-height:1.5;">Hello <strong>' + escapeHtml(name) + '</strong>,</p>' +
        '<p style="font-size:14px;color:#cbd5e1;line-height:1.5;">Use the verification code below to complete your ' +
          (purpose === "register" ? "account registration" : "two-step sign-in") + ':</p>' +
        '<div style="margin:22px 0;padding:16px;text-align:center;background:#020617;border:1px solid #2dd4bf44;border-radius:10px;">' +
          '<span style="font-family:monospace;font-size:32px;font-weight:800;letter-spacing:10px;color:#2dd4bf;">' + escapeHtml(otp) + '</span>' +
        '</div>' +
        '<p style="font-size:12px;color:#94a3b8;">This code expires in <strong>10 minutes</strong>. If you did not request this, you can safely ignore this email.</p>' +
      '</div>';

    MailApp.sendEmail({
      to: email,
      subject: subject,
      body: plainBody,
      htmlBody: htmlBody,
      name: "Story Wave Security"
    });

    return jsonResponse({ ok: true, sent: true });
  } catch (err) {
    return jsonResponse({ ok: false, error: String(err) });
  }
}

function doGet() {
  return jsonResponse({ ok: true, service: "Story Wave OTP Mailer Ready" });
}

/**
 * Run this once inside script.google.com editor (Run -> testSendEmail)
 * to authorize Gmail sending permissions and verify your account can send emails.
 */
function testSendEmail() {
  var myEmail = Session.getEffectiveUser().getEmail();
  MailApp.sendEmail({
    to: myEmail,
    subject: "Story Wave OTP Mailer Test",
    body: "Your Google Apps Script mailer is authorized and working!"
  });
  Logger.log("Test email sent to " + myEmail);
}

function jsonResponse(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
