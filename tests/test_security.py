from security import redact, contains_secret, is_high_risk


def test_redact_credentials():
    text = "logged in with password=hunter2 and cookie=session_token api_key=sk-test-xxx"
    out = redact(text)
    assert "hunter2" not in out
    assert "session_token" not in out
    assert "sk-test-xxx" not in out
    assert "[REDACTED]" in out


def test_contains_secret():
    assert contains_secret("authorization: Bearer abc123")
    assert contains_secret("token=sk-abcdef")
    assert not contains_secret("just a normal observation about the dashboard")


def test_high_risk_words():
    assert is_high_risk("click", "Send Invite")
    assert is_high_risk("click", "Pay Now")
    assert is_high_risk("click", "Delete Workspace")
    assert not is_high_risk("click", "Open Dashboard")
