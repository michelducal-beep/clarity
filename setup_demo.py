"""Cross-platform local demo controller. Requires only the Python standard library."""

import argparse
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / "backend" / ".env"
BASE_URL = "http://127.0.0.1:8000"
COMPOSE = ["docker", "compose", "--env-file", "backend/.env"]
SECRETS = ("CLARITY_TOKEN", "POSTGRES_PASSWORD", "CLARITY_VAPID_KEY")


class SetupError(Exception):
    pass


def values(lines):
    result = {}
    for line in lines:
        match = re.fullmatch(
            r"\s*(?:export\s+)?([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(.*?)\s*", line
        )
        if not match:
            continue
        key, value = match.groups()
        if key in SECRETS and key in result:
            raise SetupError(
                f"Powtórzone pole {key} w backend/.env. Pozostaw jeden wpis."
            )
        result[key] = value.strip("'\"")
    return result


def configure(path=ENV):
    """Atomic replacement. Preserve user fields; never rotate a configured secret."""
    if path.is_symlink():
        raise SetupError("Plik .env jest linkiem. Użyj zwykłego pliku.")
    old = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    lines = old.splitlines()
    template = path.with_name(".env.example").read_text(encoding="utf-8").splitlines()
    if not lines:
        lines = template
    else:
        existing = values(lines)
        lines.extend(
            line
            for line in template
            if "=" in line
            and not line.startswith("#")
            and line.split("=")[0] not in existing
        )
    entries = values(lines)
    for name in SECRETS:
        if entries.get(name):
            if name == "CLARITY_TOKEN" and not re.fullmatch(
                r"[a-zA-Z0-9._~-]{32,}", entries[name]
            ):
                raise SetupError(
                    "Token wymaga min. 32 znaków URL-safe. Sprawdź CLARITY_TOKEN."
                )
            if name == "POSTGRES_PASSWORD" and not re.fullmatch(
                r"[a-zA-Z0-9._~-]+", entries[name]
            ):
                raise SetupError(
                    "Sprawdź POSTGRES_PASSWORD. W Compose wymagane są znaki URL-safe. Nie zmieniaj hasła istniejącej bazy bez kopii i aktualizacji roli."
                )
            continue
        replacement = name + "=" + secrets.token_urlsafe(32 if name == "CLARITY_VAPID_KEY" else 36)
        if name not in entries:
            lines.append(replacement)
        else:
            lines = [
                replacement
                if re.match(r"^\s*(?:export\s+)?" + name + r"\s*=", row)
                else row
                for row in lines
            ]
    text = "\n".join(lines) + "\n"
    if text != old:
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".env.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
                out.write(text)
                out.flush()
                os.fsync(out.fileno())
            os.replace(temp, path)
        finally:
            Path(temp).unlink(missing_ok=True)
    if os.name != "nt":
        path.chmod(0o600)
    return values(lines)


def run(args, reason, capture=False):
    result = subprocess.run(
        args,
        cwd=ROOT,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        text=True,
        timeout=40 if capture else 1800,
    )
    if result.returncode:
        raise SetupError(reason)
    return result.stdout.strip() if capture else ""


def inventory():
    print(f"Python {sys.version.split()[0]} · SQLite {sqlite3.sqlite_version}")
    for tool in ("node", "npm", "docker", "ollama", "tailscale"):
        print(tool, "wykryto" if shutil.which(tool) else "brak")
    print("Node.js i npm są w obrazie budowania. Ollama i Tailscale są opcjonalne.")


def port_free():
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 8000))
        except OSError:
            return False
    return True


def check_stack(conf):
    # Do not send a bearer token to whatever process happens to own :8000.
    # Check status from inside the matching container, using its own environment.
    probe = """import os,json,urllib.request
t=os.environ['CLARITY_TOKEN']
r=urllib.request.Request('http://127.0.0.1:8000/status',headers={'Authorization':'Bearer '+t})
status=json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r,timeout=8))
assert status['storage']=='PostgreSQL'
"""
    run(
        COMPOSE + ["exec", "-T", "api", "python", "-c", probe],
        "Brak dostępu do API lub bazy. Sprawdź docker compose --env-file backend/.env ps oraz zgodność hasła istniejącego wolumenu.",
        True,
    )
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with local.open(BASE_URL + "/health", timeout=8) as response:
        if json.load(response).get("status") != "ok":
            raise SetupError("Sprawdź /health.")
    with local.open(BASE_URL + "/version.json", timeout=8) as response:
        version = json.load(response).get("version", "")
    if not re.fullmatch(r"(?:lokalna|[a-f0-9]{12})/[a-f0-9]{12}", version):
        raise SetupError("Brak identyfikatora wersji. Uruchom start.")
    print("Clarity i PostgreSQL działają.", BASE_URL, version)
    revision = os.getenv("CLARITY_REVISION", "")[:12]
    if revision and version.split("/")[0] != revision:
        print("Wersja kontenera różni się od lokalnego kodu. Uruchom start.")
    print("W aplikacji użyj ⓘ i wartości CLARITY_TOKEN z backend/.env.")
    missing = [
        k
        for k, v in conf.items()
        if not v and (k.endswith("_API_KEY") or k in ("OLLAMA_MODEL", "SEC_USER_AGENT"))
    ]
    print("Opcjonalne integracje bez konfiguracji:", ", ".join(missing) or "brak")


def control(action):
    if action == "configure":
        configure()
        print("Konfiguracja backend/.env gotowa.")
        return
    inventory()
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, timeout=5,
            text=True, stderr=subprocess.DEVNULL,
        ).strip()
        if re.fullmatch("[0-9a-f]{40}", revision):
            os.environ["CLARITY_REVISION"] = revision
    except (OSError, subprocess.SubprocessError):
        pass
    print("Port 8000 wolny" if port_free() else "Port 8000 zajęty lub niedostępny")
    if not shutil.which("docker"):
        raise SetupError(
            "Zainstaluj Docker z Compose v2 lub użyj wariantu SQLite z README.md."
        )
    run(
        ["docker", "info"],
        "Uruchom Docker Desktop lub usługę Docker i sprawdź dostęp do silnika.",
        True,
    )
    run(
        ["docker", "compose", "version"],
        "Zainstaluj Docker Compose v2 z obsługą --wait.",
        True,
    )
    if action in ("setup", "start"):
        conf = configure()
    else:
        if not ENV.exists():
            raise SetupError(
                "Brak backend/.env. Dla nowego projektu wykonaj setup. Dla istniejącego wolumenu odtwórz konfigurację z kopii."
            )
        conf = values(ENV.read_text(encoding="utf-8-sig").splitlines())
    if action == "stop":
        run(COMPOSE + ["stop"], "Sprawdź stan usług Compose.")
        print("Zatrzymano usługi. Dane pozostały w wolumenie.")
        return
    if action in ("setup", "start"):
        if not port_free() and not run(
            COMPOSE + ["ps", "--status", "running", "-q", "api"],
            "Sprawdź stan Compose.",
            True,
        ):
            raise SetupError(
                "Port 8000 jest używany. Zwolnij go przed startem. Żaden obcy proces nie został zatrzymany."
            )
        run(
            COMPOSE + ["up", "-d", "--wait", "--wait-timeout", "120", "--build"],
            "Uruchom doctor i sprawdź docker compose --env-file backend/.env ps. Zachowaj wolumen.",
        )
    check_stack(conf)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=("configure", "setup", "start", "stop", "doctor"),
        nargs="?",
        default="configure",
    )
    try:
        control(parser.parse_args().action)
    except SetupError as exc:
        sys.exit(str(exc))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        sys.exit(
            "Sprawdź prawa do katalogu, dostęp do Dockera i gotowość API na 127.0.0.1:8000. Więcej w docs/setup.md."
        )
