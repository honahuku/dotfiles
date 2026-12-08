"""ロックに必要な権限を取得できないときの案内を検証する。"""

import errno

import pytest


@pytest.mark.parametrize("error_number", [errno.EROFS, errno.EACCES, errno.EPERM])
def test_lock_permission_error_explains_retry(tasks, monkeypatch, error_number):
    def deny_open(*args, **kwargs):
        raise OSError(error_number, "access denied")

    monkeypatch.setattr("builtins.open", deny_open)
    with pytest.raises(ValueError) as exc:
        tasks.module.load()
    message = str(exc.value)
    assert str(tasks.store_path) + ".lock" in message
    assert "読み取り操作にもロックが必要" in message
    assert "サンドボックス外で同じコマンドを再実行" in message


def test_other_lock_errors_are_preserved(tasks, monkeypatch):
    def fail_open(*args, **kwargs):
        raise OSError(errno.ENOSPC, "no space")

    monkeypatch.setattr("builtins.open", fail_open)
    with pytest.raises(OSError) as exc:
        tasks.module.load()
    assert exc.value.errno == errno.ENOSPC
