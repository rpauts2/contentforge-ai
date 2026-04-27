from app.modules.product_forge import ProductDraft, render_html


def test_render_html_includes_markdown_headings_and_lists() -> None:
    draft = ProductDraft(
        type="checklist",
        title="Test Title",
        description="",
        body_markdown="""# Heading

- item 1
- item 2

## Sub

Some **bold** text.""",
    )
    html = render_html(draft)
    assert "<h1>Test Title</h1>" in html
    # markdown's `toc` extension auto-injects ids; just check the heading text is there.
    assert ">Heading</h1>" in html
    assert "<li>item 1</li>" in html
    assert "<strong>bold</strong>" in html
    # TOC must show the H2.
    assert "Содержание" in html
    assert "Sub" in html


def test_render_html_uses_style_palette() -> None:
    draft = ProductDraft(
        type="pdf",
        title="Crypto Guide",
        description="",
        body_markdown="text",
        style_config={"colors": ["#0B0F19", "#F7B500"], "fonts": ["Inter"]},
    )
    html = render_html(draft)
    assert "#0B0F19" in html
    assert "#F7B500" in html
    assert "Inter" in html


def test_render_html_escapes_title() -> None:
    draft = ProductDraft(type="pdf", title="<script>x</script>", description="", body_markdown="ok")
    html = render_html(draft)
    assert "<script>x</script>" not in html.split("</head>", 1)[1].split("<body>", 1)[1].split("</body>")[0].split('<h1>', 1)[1]
    assert "&lt;script&gt;" in html
