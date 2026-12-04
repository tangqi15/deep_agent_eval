from typing import Literal

from pydantic import Field, SecretStr

from ai_eval.config.base_settings import BaseSettingsWithEnv


class MailSettings(BaseSettingsWithEnv):
    host: str = ""
    port: int = Field(default=465, ge=1, le=65535)
    security: Literal["ssl", "starttls"] = "ssl"
    username: str = ""
    password: SecretStr = SecretStr("")
    sender: str = ""
    recipients: str = ""
    timeout: float = Field(default=15, gt=0)

    model_config = {"env_prefix": "SMTP_"}


mail_settings = MailSettings()
