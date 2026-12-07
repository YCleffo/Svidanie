from app.legal import sanitize_html


def test_legal_html_keeps_formatting() -> None:
    body = '<h2>Title</h2><table><tbody><tr><td><strong>Text</strong></td></tr></tbody></table><a href="/privacy">Link</a>'
    assert sanitize_html(body) == body.replace(
        'href="/privacy"', 'href="/privacy" rel="noopener noreferrer"'
    )


def test_legal_html_removes_active_content() -> None:
    body = '<p onclick="alert(1)">A</p><script>alert(1)</script><svg><a href="javascript:alert(1)">X</a></svg><a href="java&#x09;script:alert(1)">B</a><img src=x onerror=alert(1)>'
    assert sanitize_html(body) == "<p>A</p><a>B</a>"


def test_historical_legal_body_is_sanitized_on_read() -> None:
    from datetime import UTC, date, datetime
    from uuid import uuid4

    from app.legal import LegalView

    item = LegalView(
        id=uuid4(),
        slug="privacy",
        title="Historical",
        notice="",
        body='<p>Safe</p><img src=x onerror=alert(1)><a href="javascript:alert(1)">Bad</a>',
        effective_on=date.today(),
        created_at=datetime.now(UTC),
        published_at=None,
    )
    assert item.body == "<p>Safe</p><a>Bad</a>"
