"""A small MCP server that sends email over SMTP.

We write our own because it is short and shows what an MCP server is: a
program that lists some tools and runs them when a client asks. CrewAI starts
this file as a child process and talks to it over stdin/stdout ("stdio").

Settings come from job_agent/config.py:
  TEST_RECIPIENT  if set, every email goes here instead of the real address
  SMTP_HOST, SMTP_PORT, SMTP_FROM_NAME, and SMTP_USER/SMTP_PASSWORD (from .env)

Run it alone to check it starts:  python -m job_agent.email_mcp_server
"""

import mimetypes
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from job_agent import config

mcp = FastMCP("smtp-email", log_level="WARNING")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")


def _build_message(to: str, subject: str, body: str, attachment_path: str | None) -> EmailMessage:
    sender = config.SMTP_USER or "me@example.com"
    msg = EmailMessage()
    msg["From"] = formataddr((config.SMTP_FROM_NAME, sender))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid()
    msg.set_content(body)
    if attachment_path:
        path = Path(attachment_path)
        mime, _ = mimetypes.guess_type(path.name)
        maintype, subtype = (mime or "application/octet-stream").split("/")
        msg.add_attachment(path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name)
    return msg


def _login(server: smtplib.SMTP) -> None:
    # Gmail closes the connection on smtplib's default AUTH PLAIN from some networks,
    # with no error message. AUTH LOGIN works and gives a clear error if the password is wrong.
    server.ehlo()
    server.user, server.password = config.SMTP_USER, config.SMTP_PASSWORD
    server.auth("LOGIN", server.auth_login, initial_response_ok=False)


@mcp.tool()
def send_email(to: str, subject: str, body: str, attachment_path: str = "") -> str:
    """Send one email, optionally with one file attached (for example a resume PDF).

    Args:
        to: recipient email address
        subject: email subject line
        body: plain text body
        attachment_path: absolute path of a file to attach, or empty string
    """
    if not EMAIL_RE.match(to):
        return f"ERROR: '{to}' is not a valid email address. Nothing was sent."
    if attachment_path and not Path(attachment_path).is_file():
        return f"ERROR: attachment not found at {attachment_path}. Nothing was sent."

    real_to = to
    if config.TEST_RECIPIENT:
        to = config.TEST_RECIPIENT
        body = f"[TEST MODE: this email was meant for {real_to}]\n\n{body}"

    msg = _build_message(to, subject, body, attachment_path or None)

    host, port = config.SMTP_HOST, config.SMTP_PORT
    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as server:
            _login(server)
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.starttls(context=context)
            _login(server)
            server.send_message(msg)
    return f"SENT: email to {to} (message id {msg['Message-ID']})."


if __name__ == "__main__":
    mcp.run()  # stdio transport
