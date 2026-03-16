import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def send_verification_email(to_email: str, otp: str) -> bool:
    smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")

    if not smtp_username or not smtp_password:
        print(f"\n[MOCK EMAIL] To: {to_email} | Verification Code: {otp}\n(Please configure SMTP_USERNAME and SMTP_PASSWORD in .env to send real emails.)\n", flush=True)
        return True

    msg = MIMEMultipart("alternative")
    msg["Subject"] = "CurricuForge - Your Verification Code"
    msg["From"] = smtp_username
    msg["To"] = to_email

    text = f"Your CurricuForge verification code is: {otp}\n\nPlease enter this code to complete your registration."
    html = f"""\
    <html>
      <body>
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; text-align: center;">
            <h2 style="color: #7c3aed;">Welcome to CurricuForge!</h2>
            <p>Your verification code is:</p>
            <div style="background-color: #f3f4f6; margin: 20px auto; padding: 15px; border-radius: 8px; max-width: 250px; font-size: 24px; font-weight: bold; letter-spacing: 5px; color: #1e293b;">
                {otp}
            </div>
            <p style="color: #64748b; font-size: 14px;">Please enter this code in the application to complete your registration.</p>
        </div>
      </body>
    </html>
    """
    
    msg.attach(MIMEText(text, "plain"))
    msg.attach(MIMEText(html, "html"))

    try:
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(smtp_username, smtp_password)
        server.sendmail(smtp_username, to_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"Failed to send email: {e}", flush=True)
        return False
