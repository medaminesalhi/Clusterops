import paramiko
import base64
from dataclasses import dataclass


@dataclass
class SSHCreds:
    ip: str
    user: str
    password: str


def ps_encoded(script: str) -> str:
    b = script.encode("utf-16le")
    return base64.b64encode(b).decode("ascii")


class SSHRunner:
    def __init__(self, creds: SSHCreds):
        self.creds = creds

    def run(self, command: str, timeout: int = 600) -> tuple[str, str, int]:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        client.connect(
            hostname=self.creds.ip,
            username=self.creds.user,
            password=self.creds.password,
            timeout=20,
            banner_timeout=20,
            auth_timeout=20,
            look_for_keys=False,
            allow_agent=False
        )

        try:
            stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
            out = stdout.read().decode(errors="ignore")
            err = stderr.read().decode(errors="ignore")
            code = stdout.channel.recv_exit_status()
            return out, err, code
        finally:
            client.close()

    def run_powershell_encoded(self, script: str, timeout: int = 600) -> tuple[str, str, int]:
        enc = ps_encoded(script)
        cmd = f"powershell -NoProfile -ExecutionPolicy Bypass -EncodedCommand {enc}"
        return self.run(cmd, timeout=timeout)