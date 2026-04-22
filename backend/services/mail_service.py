import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


class MailService:
    def __init__(
        self,
        mail_server,
        mail_port,
        mail_username,
        mail_password,
        mail_use_tls,
        mail_use_ssl,
        default_sender
    ):
        self.mail_server = mail_server
        self.mail_port = mail_port
        self.mail_username = mail_username
        self.mail_password = mail_password
        self.mail_use_tls = mail_use_tls
        self.mail_use_ssl = mail_use_ssl
        self.default_sender = default_sender

    def send_email(self, to_email: str, subject: str, html_body: str):
        message = MIMEMultipart()
        message["From"] = self.default_sender
        message["To"] = to_email
        message["Subject"] = subject

        message.attach(MIMEText(html_body, "html", "utf-8"))

        server = None

        try:
            if self.mail_use_ssl:
                server = smtplib.SMTP_SSL(
                    self.mail_server,
                    self.mail_port,
                    timeout=20
                )
            else:
                server = smtplib.SMTP(
                    self.mail_server,
                    self.mail_port,
                    timeout=20
                )

            server.ehlo()

            if self.mail_use_tls:
                server.starttls()
                server.ehlo()

            server.login(self.mail_username, self.mail_password)
            server.sendmail(self.default_sender, to_email, message.as_string())

            print(f"MAIL SUCCESS: email sent to {to_email}")

        except Exception as e:
            print("MAIL ERROR:", str(e))
            raise Exception(f"SMTP ERROR: {str(e)}")

        finally:
            if server is not None:
                try:
                    server.quit()
                except Exception:
                    pass

    def send_account_approved_email(self, to_email: str, first_name: str):
        subject = "Votre compte ClusterOps a été approuvé"

        html_body = f"""
        <html>
          <body style="font-family: Arial, sans-serif; background:#f7f9fc; padding:24px; color:#153252;">
            <div style="max-width:600px; margin:0 auto; background:#ffffff; border-radius:16px; padding:32px; border:1px solid #dde7f1;">
              <h2 style="margin-top:0; color:#153252;">Bonjour {first_name},</h2>

              <p style="font-size:15px; line-height:1.7; color:#4f6782;">
                Votre compte sur la plateforme <strong>ClusterOps</strong> a été approuvé.
              </p>

              <p style="font-size:15px; line-height:1.7; color:#4f6782;">
                Vous pouvez maintenant vous connecter et accéder à votre espace.
              </p>

              <div style="margin-top:28px;">
                <a href="http://localhost:4200/login"
                   style="display:inline-block; padding:12px 20px; background:#1f8dff; color:#ffffff; text-decoration:none; border-radius:10px; font-weight:700;">
                  Se connecter
                </a>
              </div>

              <p style="margin-top:28px; font-size:13px; color:#7b91a8;">
                Administration ClusterOps
              </p>
            </div>
          </body>
        </html>
        """

        self.send_email(
            to_email=to_email,
            subject=subject,
            html_body=html_body
        )

    def send_manual_notification_email(self, to_email: str, first_name: str, user_status: str):
        subject = "Notification de la plateforme ClusterOps"

        status_message = {
            "approved": "Votre compte est approuvé. Vous pouvez maintenant vous connecter.",
            "pending": "Votre compte est actuellement en attente de validation.",
            "rejected": "Votre demande d'accès n'a pas été approuvée.",
            "suspended": "Votre compte a été suspendu. Contactez l'administration pour plus d'informations."
        }.get(user_status, "Une mise à jour a été effectuée sur votre compte.")

        html_body = f"""
        <html>
          <body style="font-family: Arial, sans-serif; background:#f7f9fc; padding:24px; color:#153252;">
            <div style="max-width:600px; margin:0 auto; background:#ffffff; border-radius:16px; padding:32px; border:1px solid #dde7f1;">
              <h2 style="margin-top:0; color:#153252;">Bonjour {first_name},</h2>

              <p style="font-size:15px; line-height:1.7; color:#4f6782;">
                {status_message}
              </p>

              <p style="font-size:15px; line-height:1.7; color:#4f6782;">
                Pour toute question, vous pouvez contacter l’administration de la plateforme.
              </p>

              <div style="margin-top:28px;">
                <a href="http://localhost:4200/login"
                   style="display:inline-block; padding:12px 20px; background:#1f8dff; color:#ffffff; text-decoration:none; border-radius:10px; font-weight:700;">
                  Ouvrir la plateforme
                </a>
              </div>

              <p style="margin-top:28px; font-size:13px; color:#7b91a8;">
                Administration ClusterOps
              </p>
            </div>
          </body>
        </html>
        """

        self.send_email(
            to_email=to_email,
            subject=subject,
            html_body=html_body
        )