from app.legal import sanitize_html


def test_legal_html_keeps_formatting() -> None:
    body = '<h2>Title</h2><table><tbody><tr><td><strong>Text</strong></td></tr></tbody></table><a href="/privacy">Link</a>'
    assert sanitize_html(body) == body.replace(
        'href="/privacy"', 'href="/privacy" rel="noopener noreferrer"'
    )


def test_legal_html_removes_active_content() -> None:
    body = '<p onclick="alert(1)">A</p><script>alert(1)</script><svg><a href="javascript:alert(1)">X</a></svg><a href="java&#x09;script:alert(1)">B</a><img src=x onerror=alert(1)>'
    assert sanitize_html(body) == "<p>A</p><a>B</a>"
