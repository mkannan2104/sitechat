"""Every email the product sends, built from one set of shared parts.

Each template turns a context dict into a subject, a preview line, a heading and a list of content blocks. The same
blocks are rendered twice: as responsive HTML (table layout that holds up in Gmail, Outlook desktop/web and phone mail
apps) and as a plain-text version. All values are escaped when rendered, so templates never build HTML by hand.

Required values are checked before rendering. A missing value raises TemplateError; for notifications (not codes or
security emails) the sender then falls back to a short generic email instead of sending nothing.
"""
from __future__ import annotations
import html, re, textwrap
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable
from ..config import settings
from .schedule import zone

# ------------------------------------------------------------------ palette (calm, readable, no pure black)
BRAND = "#4b54b4"
INK = "#1f2937"
BODY = "#374151"
MUTED = "#6b7280"
LINE = "#e5e7eb"
CANVAS = "#f4f5f7"
SOFT = "#f8f9fb"
NOTICE_BG = "#fbf7ec"
NOTICE_LINE = "#eadfbf"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


class TemplateError(ValueError):
    """A template was asked to render without the values it needs."""


# ------------------------------------------------------------------ content blocks
@dataclass(frozen=True)
class P:                      # paragraph
    text: str


@dataclass(frozen=True)
class Sub:                    # small section heading
    text: str


@dataclass(frozen=True)
class Facts:                  # label / value table (status, timestamps, results)
    rows: tuple


@dataclass(frozen=True)
class Code:                   # one-time code with its expiry line
    code: str
    note: str


@dataclass(frozen=True)
class Steps:                  # numbered list, e.g. "What you can do"
    title: str
    items: tuple


@dataclass(frozen=True)
class Notice:                 # highlighted box for security information
    title: str
    text: str
    link: tuple | None = None   # (label, url)


@dataclass
class Email:
    kind: str
    subject: str
    preheader: str
    heading: str
    blocks: list
    cta: tuple | None
    security: bool
    category: str | None
    html: str = ""
    text: str = ""


@dataclass(frozen=True)
class Template:
    label: str                       # plain name shown in the email history
    category: str | None             # notification setting that can turn it off (None: always sent)
    required: tuple                  # context keys that must be present
    build: Callable[[dict], tuple]   # ctx -> (subject, preheader, heading, blocks, cta)
    security: bool = False           # sign-in / password emails: extra notice, cannot be unsubscribed
    greet: bool = True
    fallback_ok: bool = True         # may be replaced by the generic email if values are missing


# ------------------------------------------------------------------ helpers
def url(path: str = "") -> str:
    return settings.app_url.rstrip("/") + path


def first_name(name: str | None) -> str:
    n = (name or "").strip().split()
    return n[0][:40] if n else ""


def fmt_time(dt: datetime | None, tz: str | None) -> str:
    """'Thu 17 Dec 2026, 16:30 IST' in the reader's time zone. Accepts naive UTC (as stored) or aware datetimes."""
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(zone(tz))
    abbr = local.strftime("%Z")
    if not abbr or abbr[0] in "+-":
        off = local.strftime("%z")
        abbr = f"UTC{off[:3]}:{off[3:]}" if off not in ("+0000", "") else "UTC"
    return f"{local:%a} {local.day} {local:%b %Y}, {local:%H:%M} {abbr}"


def fmt_clock(dt: datetime | None, tz: str | None) -> str:
    """Just the time, '16:40 IST'."""
    full = fmt_time(dt, tz)
    return full.split(", ", 1)[1] if ", " in full else full


def plural(n: int, word: str, many: str | None = None) -> str:
    return f"{n} {word if n == 1 else (many or word + 's')}"


def took(seconds: float | None) -> str:
    if not seconds or seconds < 60:
        return "under a minute"
    m = round(seconds / 60)
    return plural(m, "minute") if m < 90 else f"about {plural(round(m / 60), 'hour')}"


def device_label(user_agent: str | None) -> str:
    """'Chrome on macOS' from a browser's user agent; 'Unknown device' when it can't tell."""
    ua = user_agent or ""
    browser = next((b for k, b in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("CriOS", "Chrome"),
                                   ("Chrome/", "Chrome"), ("Safari/", "Safari")) if k in ua), "")
    system = next((s for k, s in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"),
                                  ("Mac OS X", "macOS"), ("Macintosh", "macOS"), ("CrOS", "ChromeOS"), ("Linux", "Linux"))
                   if k in ua), "")
    if browser and system:
        return f"{browser} on {system}"
    return browser or system or "Unknown device"


def _e(v) -> str:
    return html.escape(str(v), quote=True)


# ------------------------------------------------------------------ HTML rendering
def _p_html(text: str) -> str:
    return f'<p style="margin:0 0 16px;font-size:15px;line-height:24px;color:{BODY}">{_e(text)}</p>'


def _block_html(b) -> str:
    if isinstance(b, P):
        return _p_html(b.text)
    if isinstance(b, Sub):
        return (f'<p style="margin:24px 0 8px;font-size:13px;line-height:20px;font-weight:600;letter-spacing:.02em;'
                f'text-transform:uppercase;color:{MUTED}">{_e(b.text)}</p>')
    if isinstance(b, Facts):
        rows = "".join(
            f'<tr><td class="fact-l" valign="top" style="padding:10px 14px;border-top:{"0" if i == 0 else "1px solid " + LINE};'
            f'font-size:13px;line-height:20px;color:{MUTED};width:38%">{_e(k)}</td>'
            f'<td class="fact-v" valign="top" style="padding:10px 14px;border-top:{"0" if i == 0 else "1px solid " + LINE};'
            f'font-size:14px;line-height:20px;color:{INK};font-weight:500">{_e(v)}</td></tr>'
            for i, (k, v) in enumerate(b.rows))
        return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
                f'style="margin:0 0 20px;border:1px solid {LINE};border-radius:10px;background:{SOFT};border-collapse:separate">'
                f'{rows}</table>')
    if isinstance(b, Code):
        return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:4px 0 20px">'
                f'<tr><td align="center" style="padding:18px 12px;background:{SOFT};border:1px solid {LINE};border-radius:10px">'
                f'<span style="font-size:32px;line-height:40px;letter-spacing:10px;font-weight:600;color:{INK};'
                f'mso-line-height-rule:exactly">{_e(b.code)}</span></td></tr>'
                f'<tr><td align="center" style="padding:10px 0 0;font-size:13px;line-height:20px;color:{MUTED}">{_e(b.note)}</td></tr></table>')
    if isinstance(b, Steps):
        items = "".join(
            f'<tr><td valign="top" style="padding:0 10px 10px 0;width:22px;font-size:14px;line-height:22px;color:{BRAND};'
            f'font-weight:600">{i}.</td><td valign="top" style="padding:0 0 10px;font-size:15px;line-height:22px;color:{BODY}">'
            f'{_e(t)}</td></tr>' for i, t in enumerate(b.items, 1))
        return (f'<p style="margin:8px 0 10px;font-size:15px;line-height:22px;font-weight:600;color:{INK}">{_e(b.title)}</p>'
                f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 14px">{items}</table>')
    if isinstance(b, Notice):
        link = (f'<br><a href="{_e(b.link[1])}" style="color:{BRAND};text-decoration:underline">{_e(b.link[0])}</a>'
                if b.link else "")
        return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:4px 0 20px">'
                f'<tr><td style="padding:14px 16px;background:{NOTICE_BG};border:1px solid {NOTICE_LINE};border-radius:10px;'
                f'font-size:14px;line-height:21px;color:{BODY}"><span style="font-weight:600;color:{INK}">{_e(b.title)}</span><br>'
                f'{_e(b.text)}{link}</td></tr></table>')
    raise TemplateError(f"unknown block {type(b).__name__}")


def _button_html(label: str, href: str) -> str:
    """Bulletproof button: VML for Outlook desktop, a padded link everywhere else."""
    w = max(160, min(320, 18 + 9 * len(label)))
    return f"""<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:8px 0 24px"><tr><td>
<!--[if mso]><v:roundrect xmlns:v="urn:schemas-microsoft-com:vml" xmlns:w="urn:schemas-microsoft-com:office:word" href="{_e(href)}" style="height:44px;v-text-anchor:middle;width:{w}px;" arcsize="18%" stroke="f" fillcolor="{BRAND}"><w:anchorlock/><center style="color:#ffffff;font-family:Arial,sans-serif;font-size:15px;">{_e(label)}</center></v:roundrect><![endif]-->
<!--[if !mso]><!--><a href="{_e(href)}" class="btn" style="display:inline-block;background:{BRAND};color:#ffffff;text-decoration:none;font-size:15px;line-height:20px;font-weight:500;padding:12px 22px;border-radius:8px;mso-hide:all">{_e(label)}</a><!--<![endif]-->
</td></tr></table>"""


def _footer_lines(em: Email, unsubscribe_url: str | None) -> tuple[list[str], list[tuple[str, str]], str]:
    """(reason lines, links, copyright) shared by the HTML and text footers."""
    b = settings.brand_name
    if em.security:
        why = [f"This is a security email about your {b} account. We always send these, whatever your email settings."]
    elif em.category:
        why = [f"You're getting this because of activity on your {b} account."]
    else:
        why = [f"Sent by {b}."]
    links = [("Website", url("/")), ("Help", url("/docs")), ("Privacy", url("/privacy")), ("Terms", url("/terms"))]
    if em.category or em.security:
        links.append(("Email settings", url("/app/account/notifications")))
    if em.category and unsubscribe_url:
        links.append(("Unsubscribe", unsubscribe_url))
    return why, links, f"© {datetime.now(timezone.utc).year} {b}. All rights reserved."


def render_html(em: Email, greeting: str | None, unsubscribe_url: str | None) -> str:
    b = settings.brand_name
    body = "".join(_block_html(x) for x in em.blocks)
    hello = (f'<p style="margin:0 0 16px;font-size:15px;line-height:24px;color:{BODY}">{_e(greeting)}</p>' if greeting else "")
    cta = _button_html(*em.cta) if em.cta else ""
    why, links, copy = _footer_lines(em, unsubscribe_url)
    support = settings.contact_email
    link_html = " &nbsp;·&nbsp; ".join(f'<a href="{_e(h)}" style="color:{MUTED};text-decoration:underline">{_e(t)}</a>' for t, h in links)
    # hidden preview text, padded so mail apps don't pull body text into the preview
    pre = _e(em.preheader) + "&#847;&zwnj;&nbsp;" * 40
    return f"""<!DOCTYPE html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="X-UA-Compatible" content="IE=edge">
<meta name="x-apple-disable-message-reformatting">
<meta name="format-detection" content="telephone=no,address=no,email=no,date=no,url=no">
<meta name="color-scheme" content="light">
<meta name="supported-color-schemes" content="light">
<title>{_e(em.subject)}</title>
<!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript>
<style>table,td,p,a,span{{font-family:Arial,sans-serif !important}}</style><![endif]-->
<style>
  body{{margin:0;padding:0;-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%}}
  table{{border-collapse:collapse;mso-table-lspace:0;mso-table-rspace:0}}
  a{{color:{BRAND}}}
  @media only screen and (max-width:620px){{
    .container{{width:100% !important}}
    .px{{padding-left:20px !important;padding-right:20px !important}}
    .fact-l,.fact-v{{display:block !important;width:auto !important}}
    .fact-v{{border-top:0 !important;padding-top:0 !important}}
    .btn{{display:block !important;text-align:center !important}}
  }}
</style>
</head>
<body style="margin:0;padding:0;background:{CANVAS};font-family:{FONT};color:{INK}">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;font-size:1px;line-height:1px;color:{CANVAS}">{pre}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{CANVAS}"><tr><td align="center" style="padding:28px 12px">
<!--[if mso]><table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
<table role="presentation" class="container" width="600" cellpadding="0" cellspacing="0" border="0" style="width:600px;max-width:600px">
<tr><td class="px" style="padding:4px 32px 18px">
  <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
    <td width="32" height="32" align="center" valign="middle" style="width:32px;height:32px;background:{BRAND};border-radius:8px;color:#ffffff;font-size:16px;font-weight:600;font-family:{FONT}">{_e(b[:1])}</td>
    <td style="padding-left:10px;font-size:17px;line-height:32px;font-weight:600;color:{INK};font-family:{FONT}">{_e(b)}</td>
  </tr></table>
</td></tr>
<tr><td style="background:#ffffff;border:1px solid {LINE};border-radius:12px">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
  <tr><td class="px" style="padding:32px 32px 8px;font-family:{FONT}">
    <h1 style="margin:0 0 18px;font-size:22px;line-height:30px;font-weight:600;color:{INK}">{_e(em.heading)}</h1>
    {hello}{body}{cta}
  </td></tr>
  </table>
</td></tr>
<tr><td class="px" style="padding:22px 32px 8px;font-family:{FONT};font-size:12px;line-height:19px;color:{MUTED}">
  {"".join(f'<p style="margin:0 0 8px">{_e(w)}</p>' for w in why)}
  <p style="margin:0 0 8px">Questions? Email us at <a href="mailto:{_e(support)}" style="color:{MUTED};text-decoration:underline">{_e(support)}</a> or reply to this email.</p>
  <p style="margin:0 0 8px">{link_html}</p>
  <p style="margin:0">{_e(copy)}</p>
</td></tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->
</td></tr></table>
</body>
</html>"""


# ------------------------------------------------------------------ plain-text rendering
def _wrap(s: str, indent: str = "") -> str:
    return textwrap.fill(s, 76, initial_indent=indent, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False)


def _block_text(b) -> str:
    if isinstance(b, P):
        return _wrap(b.text)
    if isinstance(b, Sub):
        return b.text.upper()
    if isinstance(b, Facts):
        w = max(len(k) for k, _ in b.rows) if b.rows else 0
        return "\n".join(f"{k + ':':<{w + 1}}  {v}" for k, v in b.rows)
    if isinstance(b, Code):
        return f"    {b.code}\n\n{_wrap(b.note)}"
    if isinstance(b, Steps):
        return b.title + "\n" + "\n".join(_wrap(f"{i}. {t}", "") for i, t in enumerate(b.items, 1))
    if isinstance(b, Notice):
        tail = f"\n{b.link[0]}: {b.link[1]}" if b.link else ""
        return f"** {b.title} **\n{_wrap(b.text)}{tail}"
    raise TemplateError(f"unknown block {type(b).__name__}")


def render_text(em: Email, greeting: str | None, unsubscribe_url: str | None) -> str:
    parts = [settings.brand_name, "", em.heading, "=" * min(len(em.heading), 76), ""]
    if greeting:
        parts += [greeting, ""]
    for b in em.blocks:
        parts += [_block_text(b), ""]
    if em.cta:
        parts += [f"{em.cta[0]}: {em.cta[1]}", ""]
    why, links, copy = _footer_lines(em, unsubscribe_url)
    parts += ["--", *(_wrap(w) for w in why), f"Questions? Email {settings.contact_email} or reply to this email."]
    parts += [f"{t}: {h}" for t, h in links]
    parts.append(copy)
    return "\n".join(parts).strip() + "\n"


# ------------------------------------------------------------------ templates
def _expiry(ctx: dict) -> str:
    mins = int(ctx["expires_minutes"])
    until = f", until {fmt_clock(ctx['expires_at'], ctx.get('tz'))}" if ctx.get("expires_at") else ""
    return f"This code works for {plural(mins, 'minute')}{until}, and only once."


def _never_share() -> str:
    return f"{settings.brand_name} will never ask you for this code by phone, chat or email. Don't share it with anyone."


def t_verify_email(c):
    b = settings.brand_name
    return (f"Your {b} verification code", f"Enter the code to finish creating your account. It works for {c['expires_minutes']} minutes.",
            "Confirm your email address",
            [P(f"Thanks for signing up for {b}. Enter this code to confirm your email address and finish creating your account."),
             Code(c["code"], _expiry(c)),
             Notice("Keep this code private", _never_share() + " If you didn't sign up, ignore this email: no account is "
                    "created without this code.")], None)


def t_login_code(c):
    b = settings.brand_name
    return (f"Your {b} sign-in code", f"Use it within {c['expires_minutes']} minutes to finish signing in.",
            "Your sign-in code",
            [P(f"Someone entered your password to sign in to {b}. If it was you, enter this code to finish signing in."),
             Code(c["code"], _expiry(c)),
             Facts((("Time", fmt_time(c["when"], c.get("tz"))), ("Device", c["device"]), ("IP address", c["ip"] or "Unknown"))),
             Notice("Wasn't you?", _never_share() + " Someone may know your password, so please change it now.",
                    ("Reset your password", url("/forgot-password")))], None)


def t_password_reset(c):
    b = settings.brand_name
    return (f"Reset your {b} password", f"Your password reset code works for {c['expires_minutes']} minutes.",
            "Reset your password",
            [P("We got a request to reset your password. Enter this code on the reset page to choose a new one."),
             Code(c["code"], _expiry(c)),
             Notice("Didn't ask for this?", _never_share() + " If you didn't ask to reset your password, you can ignore "
                    "this email. Your password stays the same.")], None)


def t_welcome(c):
    b = settings.brand_name
    return (f"Welcome to {b}", "Your account is ready. Here's how to get your first chatbot live.",
            f"Welcome to {b}",
            [P("Your email address is confirmed and your account is ready."),
             Steps("Getting started", (
                 "Create a chatbot by entering your website address.",
                 "We read your pages and teach your chatbot. It usually takes a few minutes, and we'll email you when it's ready.",
                 "Copy one line of code to your website. Visitors can then ask questions and get answers from your own content.")),
             P("You can choose which emails you get at any time in your email settings.")],
            ("Create your first chatbot", url("/app/chatbots/new")))


def _account_change(c, settings_change: bool):
    b = settings.brand_name
    how = ("Your password was changed from your account settings." if settings_change
           else "Your password was reset with a code sent to this email address.")
    return (f"Your {b} password was changed", "If you made this change, there's nothing else to do.",
            "Your password was changed",
            [P(how + " For your security, you've been signed out on your other devices."),
             Facts((("Time", fmt_time(c["when"], c.get("tz"))), ("Device", c["device"]), ("IP address", c["ip"] or "Unknown"))),
             Notice("Wasn't you?", "Reset your password right away to secure your account, then check your chatbots.",
                    ("Reset your password", url("/forgot-password")))], None)


def t_password_changed(c):
    return _account_change(c, settings_change=False)


def t_account_alert(c):
    return _account_change(c, settings_change=True)


def t_account_deleted(c):
    b = settings.brand_name
    return (f"Your {b} account was deleted", "Your account and chatbots have been removed.",
            "Your account was deleted",
            [P("As you asked, we deleted your account. Your chatbots stopped answering straight away, and their content "
               "is being removed now."),
             Facts((("Time", fmt_time(c["when"], c.get("tz"))),)),
             P(f"Thank you for using {b}. You're welcome back any time with the same email address."),
             Notice("Wasn't you?", "Reply to this email straight away and we'll help.")], None)


def _bot_link(c) -> str:
    return url(f"/app/chatbots/{c['chatbot_id']}")


def t_chatbot_created(c):
    return (f"“{c['bot_name']}” was created. Setup has started", "We're reading your website now. It usually takes a few minutes.",
            "Your chatbot has been created",
            [P(f"Thanks for creating {c['bot_name']}. We've started setting it up from your website."),
             Facts((("Chatbot", c["bot_name"]), ("Website", c["website"]), ("Created", fmt_time(c["created_at"], c.get("tz"))),
                    ("Status", "Setting up"))),
             Steps("What happens next", (
                 "We read the pages on your website.",
                 "Your chatbot learns from what it reads. This usually takes a few minutes.",
                 "We'll email you as soon as it's ready. You can close your browser in the meantime."))],
            ("View progress", _bot_link(c)))


def t_chatbot_in_progress(c):
    retry = c["reason"] == "retry"
    rows = [("Chatbot", c["bot_name"]), ("Website", c["website"]), ("Started", fmt_time(c["started_at"], c.get("tz"))),
            ("Status", "Setting up")]
    if c.get("step"):
        rows.append(("Current step", c["step"]))
    if c.get("pages_found"):
        rows.append(("Progress", f"{plural(int(c['pages_found']), 'page')} found, {int(c.get('pages_read') or 0)} read so far"))
    return ((f"Setting up “{c['bot_name']}” again" if retry else f"Still setting up “{c['bot_name']}”"),
            "We'll email you when it's ready.",
            "We're setting up your chatbot again" if retry else "Your chatbot is still being set up",
            [P("We've started setting up your chatbot again. We'll email you as soon as it's ready." if retry else
               "Your website has more to read than usual, so setup is taking a little longer. There's nothing you need "
               "to do. We'll email you as soon as it's ready."),
             Facts(tuple(rows))],
            ("View progress", _bot_link(c)))


def t_chatbot_completed(c):
    tz = c.get("tz")
    return (f"Your chatbot “{c['bot_name']}” is ready", "It has learned your website and can answer visitors' questions.",
            "Your chatbot is ready",
            [P(f"{c['bot_name']} has finished learning your website and is ready to answer your visitors' questions."),
             Facts((("Chatbot", c["bot_name"]), ("Website", c["website"]), ("Status", "Ready"),
                    ("Pages learned", str(c["pages"])), ("Finished", fmt_time(c["finished_at"], tz)),
                    ("Time taken", took(c.get("seconds"))), ("Automatic updates", c["schedule_summary"]),
                    ("Next update", fmt_time(c["next_update"], tz) if c.get("next_update") else "None scheduled"))),
             Steps("Next steps", (
                 "Try a few questions in the preview on your chatbot's page.",
                 "Add it to your website: open “Add to your website” and copy the line of code.",
                 "Choose how often we check your website for changes under “Schedule”."))],
            ("Open your chatbot", _bot_link(c)))


def t_chatbot_failed(c):
    return (f"We couldn't finish setting up “{c['bot_name']}”", "Here's what happened and what you can do.",
            "Your chatbot isn't ready yet",
            [P(f"We couldn't finish setting up {c['bot_name']} from {c['website']}."),
             Facts((("Chatbot", c["bot_name"]), ("Website", c["website"]), ("Status", "Setup didn't finish"),
                    ("Time", fmt_time(c["failed_at"], c.get("tz"))))),
             Sub("What went wrong"), P(c["reason"]),
             Steps("What you can do", (
                 "Check that your website opens in a browser without signing in.",
                 "Make sure your pages have written text, not only images or videos.",
                 "If your website blocks automatic visits, allow them or try a different page address.",
                 "Then press “Try again” on your chatbot's page.")),
             P("Need a hand? Reply to this email and we'll help.")],
            ("Try again", _bot_link(c)))


def _period(c) -> str:
    tz = c.get("tz")
    end = fmt_time(c["period_end"], tz)
    return f"{fmt_time(c['period_start'], tz)} to {end}" if c.get("period_start") else f"Everything up to {end}"


def _next(c) -> str:
    return fmt_time(c["next_update"], c.get("tz")) if c.get("next_update") else "Automatic updates are off"


def t_update_completed(c):
    changed = int(c["new"]) + int(c["updated"]) + int(c["removed"])
    results = (f"{c['new']} new, {c['updated']} changed, {c['removed']} removed, {c['unchanged']} unchanged" if changed
               else f"No changes ({plural(int(c['unchanged']), 'page')} checked)")
    rows = [("Task", f"Checked your website for changes ({c['trigger_label']})"), ("Period covered", _period(c)),
            ("Status", "Finished"), ("Results", results), ("Pages your chatbot knows", str(c["total_pages"]))]
    if int(c.get("failed_pages") or 0):
        rows.append(("Pages we couldn't open", f"{c['failed_pages']} (we'll try them again next time)"))
    rows.append(("Next update", _next(c)))
    return (f"Update finished: “{c['bot_name']}” is up to date",
            f"{results}. Next update: {_next(c)}.", "Your chatbot is up to date",
            [P(f"We checked {c['website']} for changes and updated {c['bot_name']}." if changed else
               f"We checked {c['website']}. Nothing changed, so {c['bot_name']} already knows the latest content."),
             Facts(tuple(rows))],
            ("Open your chatbot", _bot_link(c)))


def t_update_failed(c):
    return (f"Update didn't finish: “{c['bot_name']}”", "Your chatbot keeps answering with what it already knew.",
            "We couldn't update your chatbot",
            [P(f"We couldn't check {c['website']} for changes this time. {c['bot_name']} keeps answering with what it "
               "already knew, so your visitors aren't affected."),
             Facts((("Task", f"Checked your website for changes ({c['trigger_label']})"), ("Period covered", _period(c)),
                    ("Status", "Didn't finish"), ("Next update", _next(c)))),
             Sub("What went wrong"), P(c["reason"]),
             Steps("What you can do", (
                 "Check that your website is online and opens without signing in.",
                 "Nothing else is needed: we'll try again at the next update. You can also press “Update now”."))],
            ("Open your chatbot", _bot_link(c)))


def t_update_digest(c):
    tz = c.get("tz")
    freq = c["frequency"]                                  # daily | weekly
    bots = list(c["bots"])
    ok = sum(int(x["updates_ok"]) for x in bots)
    bad = sum(int(x["updates_failed"]) for x in bots)
    convs = sum(int(x["conversations"]) for x in bots)
    status = ("Everything ran smoothly" if not bad else f"{plural(bad, 'update')} didn't finish. See below.")
    blocks = [P(f"Here's what happened with your chatbots from {fmt_time(c['period_start'], tz)} to "
                f"{fmt_time(c['period_end'], tz)}."),
              Facts((("Period", "Last 24 hours" if freq == "daily" else "Last 7 days"), ("Status", status),
                     ("Updates finished", str(ok)), ("Updates that didn't finish", str(bad)),
                     ("Conversations", str(convs))))]
    for x in bots:
        rows = [("Status", x["status_label"]), ("Updates", f"{x['updates_ok']} finished, {x['updates_failed']} didn't finish"),
                ("Changes learned", f"{x['new']} new, {x['updated']} changed, {x['removed']} removed pages"),
                ("Conversations", str(x["conversations"])),
                ("Next update", fmt_time(x["next_update"], tz) if x.get("next_update") else "Automatic updates are off")]
        if x.get("last_problem"):
            rows.append(("Last problem", x["last_problem"]))
        blocks += [Sub(x["name"]), Facts(tuple(rows))]
    word = "daily" if freq == "daily" else "weekly"
    return (f"Your {word} summary: {plural(convs, 'conversation')}, {plural(ok + bad, 'update')}",
            f"{status}. {plural(len(bots), 'chatbot')} covered.", f"Your {word} summary",
            blocks, ("Open your dashboard", url("/app")))


def t_contact(c):
    return (f"Contact form: {c['subject']}", f"From {c['from_name']}", "New message from the contact form",
            [Facts((("From", c["from_name"]), ("Email", c["from_email"]), ("Subject", c["subject"]))),
             *[P(part) for part in re.split(r"\n\s*\n", c["message"].strip()) if part.strip()],
             P("Reply to this email to answer them directly.")], None)


def t_test(c):
    b = settings.brand_name
    return (f"{b} test email", "Your email settings work.", "Your email settings work",
            [P(f"This is a test email from {b}. If you're reading it, emails are being delivered."),
             Facts((("Sent", fmt_time(c["when"], c.get("tz"))), ("Sent through", c["server"])))], None)


def t_fallback(c):
    return (f"An update from {settings.brand_name}", "There's an update on your account.", "There's an update on your account",
            [P("Something changed on your account that we wanted to let you know about. Sign in to see the details.")],
            ("Open your dashboard", url("/app")))


TEMPLATES: dict[str, Template] = {
    "verify_email": Template("Email confirmation code", None, ("code", "expires_minutes"), t_verify_email, security=True, fallback_ok=False),
    "login_code": Template("Sign-in code", None, ("code", "expires_minutes", "when", "device", "ip"), t_login_code, security=True, fallback_ok=False),
    "password_reset": Template("Password reset code", None, ("code", "expires_minutes"), t_password_reset, security=True, fallback_ok=False),
    "welcome": Template("Welcome", None, (), t_welcome),
    "password_changed": Template("Password changed", None, ("when", "device", "ip"), t_password_changed, security=True),
    "account_alert": Template("Account change", "account_alerts", ("when", "device", "ip"), t_account_alert, security=True),
    "account_deleted": Template("Account deleted", None, ("when",), t_account_deleted, security=True),
    "chatbot_created": Template("Chatbot created", "chatbot_started",
                                ("chatbot_id", "bot_name", "website", "created_at"), t_chatbot_created),
    "chatbot_in_progress": Template("Chatbot setup in progress", "chatbot_started",
                                    ("chatbot_id", "bot_name", "website", "started_at", "reason"), t_chatbot_in_progress),
    "chatbot_completed": Template("Chatbot ready", "chatbot_completed",
                                  ("chatbot_id", "bot_name", "website", "pages", "finished_at", "schedule_summary"), t_chatbot_completed),
    "chatbot_failed": Template("Chatbot setup didn't finish", "chatbot_failed",
                               ("chatbot_id", "bot_name", "website", "reason", "failed_at"), t_chatbot_failed),
    "update_completed": Template("Update finished", "crawl_completed",
                                 ("chatbot_id", "bot_name", "website", "trigger_label", "period_end", "new", "updated",
                                  "unchanged", "removed", "total_pages"), t_update_completed),
    "update_failed": Template("Update didn't finish", "crawl_failed",
                              ("chatbot_id", "bot_name", "website", "trigger_label", "period_end", "reason"), t_update_failed),
    "update_digest": Template("Summary", "update_digest", ("frequency", "period_start", "period_end", "bots"), t_update_digest),
    "contact": Template("Contact form message", None, ("from_name", "from_email", "subject", "message"), t_contact, greet=False),
    "test": Template("Test email", None, ("when", "server"), t_test),
}

# kinds stored by earlier versions, so old history rows still get a plain name
LEGACY_LABELS = {"chatbot_started": "Chatbot setup started", "crawl_completed": "Update finished",
                 "crawl_failed": "Update didn't finish"}

# what the unsubscribe page says ("Stop sending you … emails?")
CATEGORY_LABELS = {"chatbot_started": "chatbot setup progress", "chatbot_completed": "chatbot ready",
                   "chatbot_failed": "chatbot setup problem", "crawl_completed": "update finished",
                   "crawl_failed": "update problem", "account_alerts": "account change", "update_digest": "summary"}


def label_for(kind: str) -> str:
    t = TEMPLATES.get(kind)
    return t.label if t else LEGACY_LABELS.get(kind, "Email")


def validate(kind: str, ctx: dict) -> Template:
    t = TEMPLATES.get(kind)
    if t is None:
        raise TemplateError(f"no email template named '{kind}'")
    missing = [k for k in t.required if ctx.get(k) is None or (isinstance(ctx.get(k), str) and not ctx[k].strip())]
    if missing:
        raise TemplateError(f"email '{kind}' is missing: {', '.join(missing)}")
    return t


def render(kind: str, ctx: dict, *, name: str | None = None, unsubscribe_url: str | None = None) -> Email:
    """Render one email. Raises TemplateError when required values are missing."""
    t = validate(kind, ctx)
    subject, preheader, heading, blocks, cta = t.build(ctx)
    em = Email(kind, subject.strip(), preheader.strip(), heading, blocks, cta, t.security, t.category)
    greeting = (f"Hi {first_name(name)}," if first_name(name) else "Hi there,") if t.greet else None
    em.html = render_html(em, greeting, unsubscribe_url)
    em.text = render_text(em, greeting, unsubscribe_url)
    return em


def render_fallback(kind: str, *, name: str | None = None, unsubscribe_url: str | None = None) -> Email:
    """Generic email used when a notification's values are incomplete, so the person still hears something."""
    t = TEMPLATES.get(kind)
    subject, preheader, heading, blocks, cta = t_fallback({})
    em = Email(kind, subject, preheader, heading, blocks, cta, bool(t and t.security), t.category if t else None)
    greeting = f"Hi {first_name(name)}," if first_name(name) else "Hi there,"
    em.html = render_html(em, greeting, unsubscribe_url)
    em.text = render_text(em, greeting, unsubscribe_url)
    return em


def sample_contexts(now: datetime | None = None) -> dict[str, dict]:
    """Realistic example values for every template: used by previews and tests."""
    from datetime import timedelta
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    bot = {"chatbot_id": "cb_example", "bot_name": "Acme Help", "website": "https://www.example.com"}
    who = {"when": now, "device": "Chrome on macOS", "ip": "203.0.113.24"}
    code = {"code": "482913", "expires_minutes": 10, "expires_at": now + timedelta(minutes=10)}
    return {
        "verify_email": code, "login_code": {**code, **who}, "password_reset": code, "welcome": {},
        "password_changed": who, "account_alert": who, "account_deleted": {"when": now},
        "chatbot_created": {**bot, "created_at": now},
        "chatbot_in_progress": {**bot, "started_at": now - timedelta(minutes=12), "reason": "slow",
                                "step": "Reading your pages", "pages_found": 64, "pages_read": 41},
        "chatbot_completed": {**bot, "pages": 42, "finished_at": now, "seconds": 380, "schedule_summary": "Every day",
                              "next_update": now + timedelta(days=1)},
        "chatbot_failed": {**bot, "failed_at": now, "reason": "We couldn't open your website. Please check that the "
                           "address is right and the website is online."},
        "update_completed": {**bot, "trigger_label": "automatic", "period_start": now - timedelta(days=1), "period_end": now,
                             "new": 3, "updated": 5, "unchanged": 34, "removed": 1, "failed_pages": 2, "total_pages": 44,
                             "next_update": now + timedelta(days=1)},
        "update_failed": {**bot, "trigger_label": "automatic", "period_start": now - timedelta(hours=6), "period_end": now,
                          "reason": "Your website didn't respond in time.", "next_update": now + timedelta(hours=6)},
        "update_digest": {"frequency": "weekly", "period_start": now - timedelta(days=7), "period_end": now, "bots": [
            {"name": "Acme Help", "status_label": "Live", "updates_ok": 7, "updates_failed": 0, "new": 4, "updated": 9,
             "removed": 1, "conversations": 128, "next_update": now + timedelta(days=1)},
            {"name": "Acme Store", "status_label": "Live", "updates_ok": 5, "updates_failed": 2, "new": 0, "updated": 2,
             "removed": 0, "conversations": 37, "next_update": now + timedelta(hours=6),
             "last_problem": "Your website didn't respond in time."}]},
        "contact": {"from_name": "Jane Doe", "from_email": "jane@example.com", "subject": "Question about pricing",
                    "message": "Hello,\n\nDo you offer a yearly plan?\n\nThanks"},
        "test": {"when": now, "server": "smtp.example.com:587"},
    }
