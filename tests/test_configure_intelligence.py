import sys
from pathlib import Path
from dotenv import dotenv_values
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from configure_intelligence import repair, RATES


def test_persistent_configuration_preserves_keys_and_db(tmp_path):
    source=tmp_path/"old.env"
    target=tmp_path/"new.env"
    source.write_text("EODHD_API_KEY=fixture-source\nANTHROPIC_API_KEY=fixture-old\nOLLAMA_MODEL=qwen-fixture\nANTHROPIC_MODEL=sonnet-fixture\nDATABASE_URL=private\n",encoding="utf-8-sig")
    target.write_text("ANTHROPIC_API_KEY=fixture-current\nCLARITY_DB=keep.sqlite3\nCLARITY_TOKEN=keep-token\n",encoding="utf-8-sig")
    initial=source.read_bytes()
    repair(target,source,ask=lambda _: "10")
    cfg=dotenv_values(target)
    assert cfg["EODHD_API_KEY"]=="fixture-source"
    assert cfg["ANTHROPIC_API_KEY"]=="fixture-current"
    assert cfg["CLARITY_DB"]=="keep.sqlite3" and cfg["CLARITY_TOKEN"]=="keep-token"
    assert "DATABASE_URL" not in cfg
    assert cfg["CLARITY_CHAT_PROVIDER"]=="anthropic"
    assert cfg["NEWS_INTERVAL_MINUTES"]=="30"
    assert all(cfg[x]=="10" for x in RATES)
    assert source.read_bytes()==initial


def test_invalid_budget_does_not_change_target(tmp_path):
    target=tmp_path/"target.env"
    target.write_text("ANTHROPIC_API_KEY=fixture\nANTHROPIC_MODEL=fixture\nOLLAMA_MODEL=fixture\n")
    before=target.read_bytes()
    with pytest.raises(ValueError):
        repair(target,ask=lambda _: "not a budget")
    assert target.read_bytes()==before
