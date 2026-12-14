"""Initialize missing local credentials without printing or replacing existing values."""

from pathlib import Path
import secrets, os

path = Path(__file__).parent / "backend" / ".env"
lines = (
    (path if path.exists() else path.with_name(".env.example")).read_text().splitlines()
)
for name in ("CLARITY_TOKEN", "POSTGRES_PASSWORD"):
    prefix = name + "="
    if not any(line.startswith(prefix) for line in lines):
        lines.append(prefix)
    lines = [
        line + secrets.token_urlsafe(36) if line == prefix else line for line in lines
    ]
with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write("\n".join(lines) + "\n")
