# utils/emails.py

# =========================== #
#        Standard Imports     #
# =========================== #
from datetime import datetime
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
import smtplib

# =========================== #
#       Internal Imports      #
# =========================== #
from core.config import settings
from core.exceptions import APIException

# =========================== #
#        Router Imports       #
# =========================== #
from fastapi import HTTPException, status


# ========== Constants ==========
# BASE_DIR = settings.BASE_DIR
BASE_DIR = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = BASE_DIR / "templates"
LOGO_PATH = BASE_DIR / "static" / "images" / "logo.png"
LOGO_CID = "logo"


# ========== Email Sending Utility ==========
def send_email_with_template(
    to_email: str,
    subject: str,
    template_name: str,
    context: dict = {},
    embed_logo: bool = True,
) -> None:
    """
    General-purpose email sending function using HTML templates.

    Args:
        to_email (str): Recipient's email.
        subject (str): Email subject line.
        template_name (str): HTML template filename.
        context (dict): Variables for HTML substitution.
        embed_logo (bool): Whether to embed the logo inline.
    Raises:
            APIException: If email sending fails or the template is not found.
    """
    try:
        # --- Load and render template ---
        template_path = TEMPLATES_DIR / template_name
        if not template_path.exists():
            raise FileNotFoundError(f"Email template '{template_name}' not found")

        html_content = template_path.read_text()
        for key, value in context.items():
            html_content = html_content.replace(f"{{{{ {key} }}}}", str(value))

        # --- Construct email ---
        msg = MIMEMultipart()
        msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(html_content, "html"))

        # --- Add embedded logo ---
        if embed_logo and LOGO_PATH.exists():
            with open(LOGO_PATH, "rb") as img:
                image = MIMEImage(img.read())
                image.add_header("Content-ID", f"<{LOGO_CID}>")
                image.add_header("Content-Disposition", "inline", filename="logo.png")
                msg.attach(image)

        # --- SMTP connection ---
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            if settings.SMTP_USE_TLS:
                server.starttls()
                server.ehlo()

            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_FROM_EMAIL, to_email, msg.as_string())

    except Exception as e:
        import traceback; traceback.print_exc()
        raise APIException(
            message="Email sending failed",
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            errors=[{"field": None, "message": str(e)}]
        )
