import json
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from ai_eval.config.mail_settings import mail_settings


class MailConfigurationError(ValueError):
    pass


def send_alert_email(event: dict) -> None:
    """通过配置的 SMTP 服务发送告警；失败时抛出异常交给接口处理。"""
    config = mail_settings
    recipients = [address.strip() for address in config.recipients.split(",") if address.strip()]
    if not config.host or not config.sender or not recipients:
        raise MailConfigurationError("SMTP_HOST、SMTP_SENDER 和 SMTP_RECIPIENTS 必须配置")
    if config.username and not config.password.get_secret_value():
        raise MailConfigurationError("配置 SMTP_USERNAME 时必须配置 SMTP_PASSWORD")

    message = EmailMessage()
    message["Subject"] = "[Langfuse] 告警通知"
    message["From"] = config.sender
    message["To"] = ", ".join(recipients)
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid()
    message.set_content("收到 Langfuse 告警，事件详情如下：\n\n" + json.dumps(event, ensure_ascii=False, indent=2))

    context = ssl.create_default_context()
    if config.security == "ssl":
        client = smtplib.SMTP_SSL(config.host, config.port, timeout=config.timeout, context=context)
    else:
        client = smtplib.SMTP(config.host, config.port, timeout=config.timeout)
    with client:
        if config.security == "starttls":
            client.starttls(context=context)
        if config.username:
            client.login(config.username, config.password.get_secret_value())
        refused = client.send_message(message, from_addr=config.sender, to_addrs=recipients)
        if refused:
            raise smtplib.SMTPException("部分收件人被邮件服务器拒绝")
