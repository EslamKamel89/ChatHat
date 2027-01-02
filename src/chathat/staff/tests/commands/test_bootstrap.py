import asyncio
import os
import sys

import pytest

from chathat.core.tests.database.support import (
    disposable_database,
    execute,
    migrate,
    scalar,
)
from chathat.staff.commands.bootstrap import main
from chathat.staff.models.access import PermissionCode


@pytest.mark.parametrize(
    "args",
    [
        ("grant", "alex"),
        ("revoke", "alex"),
        ("grant", "alex", "staff.access", "--all"),
        ("revoke", "alex", "staff.access", "members.read"),
        ("create", "alex", "staff.access"),
        ("disable", "alex", "--all"),
        ("authorize", "alex"),
    ],
)
def test_invalid_permission_arguments(
    monkeypatch: pytest.MonkeyPatch,
    args: tuple[str, ...],
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(sys, "argv", ["bootstrap", *args])
    monkeypatch.delenv("CHATHAT_DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as error:
        asyncio.run(main())
    assert error.value.code == 2
    assert "Database required" not in capsys.readouterr().err


def test_bulk_permission_replay(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def invoke(action: str, *codes: str) -> str:
        monkeypatch.setattr(sys, "argv", ["bootstrap", action, "alex", *codes])
        asyncio.run(main())
        return capsys.readouterr().out.strip()

    with disposable_database() as url:
        migrate(url, "head")
        for key in tuple(os.environ):
            if key.startswith("CHATHAT_"):
                monkeypatch.delenv(key)
        monkeypatch.setenv("CHATHAT_ENVIRONMENT", "test")
        monkeypatch.setenv(
            "CHATHAT_DATABASE_URL", url.render_as_string(hide_password=False)
        )
        asyncio.run(
            execute(
                url,
                "INSERT INTO platform_operators (username,password_hash,disabled) VALUES ('alex','unused',false)",
            )
        )
        assert invoke("grant", "staff.access") == "Updated"
        assert invoke("grant", "--all") == "Updated"
        assert invoke("grant", "--all") == "Unchanged"
        count = "SELECT count(*) FROM platform_operator_permissions"
        assert asyncio.run(scalar(url, count)) == len(PermissionCode)
        assert invoke("revoke", "directory.view", "directory.view") == "Updated"
        assert invoke("revoke", "--all") == "Updated"
        assert invoke("revoke", "--all") == "Unchanged"
        assert asyncio.run(scalar(url, count)) == 0
        history = """
            SELECT array_agg(action || ' ' || permission_code ORDER BY action, permission_code)
            FROM staff_events
        """
        assert asyncio.run(scalar(url, history)) == sorted(
            f"{action} {code.value}"
            for action in ("grant", "revoke")
            for code in PermissionCode
        )
