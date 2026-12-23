import importlib.util
from pathlib import Path
from unittest.mock import patch

import pytest

root = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("setup_demo", root / "setup_demo.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


def test_atomic_idempotent_setup(tmp_path):
    path = tmp_path / ".env"
    path.with_name(".env.example").write_text(
        "CLARITY_TOKEN=\nPOSTGRES_PASSWORD=\nNEW=\n"
    )
    path.write_text("MARKETAUX_API_KEY=example\n")
    conf = setup.configure(path)
    assert conf["MARKETAUX_API_KEY"] == "example"
    assert len(conf["CLARITY_TOKEN"]) >= 32
    assert setup.configure(path) == conf
    path.write_text("CLARITY_TOKEN=a\nCLARITY_TOKEN=b\n")
    with pytest.raises(setup.SetupError):
        setup.configure(path)
    assert path.read_text() == "CLARITY_TOKEN=a\nCLARITY_TOKEN=b\n"


def test_command_order_and_no_secret_in_arguments(capsys):
    commands = []
    with (
        patch.object(setup.shutil, "which", return_value="/bin/example"),
        patch.object(setup, "run", side_effect=lambda args, *a: commands.append(args)),
        patch.object(setup, "port_free", return_value=True),
        patch.object(setup, "configure", return_value={"CLARITY_TOKEN": "hidden"}),
        patch.object(setup, "check_stack") as stack,
    ):
        setup.control("setup")
        stack.assert_called_once()
    assert "--build" in commands[-1] and "--wait" in commands[-1]
    assert "hidden" not in repr(commands) + capsys.readouterr().out


def test_port_in_use():
    with (
        patch.object(setup.shutil, "which", return_value="/bin/example"),
        patch.object(setup, "run", return_value=""),
        patch.object(setup, "port_free", return_value=False),
        patch.object(setup, "configure", return_value={}),
    ):
        with pytest.raises(setup.SetupError, match="Port 8000"):
            setup.control("start")
