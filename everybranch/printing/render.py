"""HTML → PDF with WeasyPrint (CSS Paged Media: page sizes, page numbers, cross-references)."""

from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string

PRINT_CSS = Path(settings.BASE_DIR) / "static" / "css" / "print.css"


def pdf(template: str, context: dict) -> tuple[bytes, int]:
    from weasyprint import CSS, HTML

    html = render_to_string(template, context)
    document = HTML(string=html, base_url=str(settings.BASE_DIR)).render(
        stylesheets=[CSS(filename=str(PRINT_CSS))]
    )
    return document.write_pdf(), len(document.pages)


def data_uri(field_file) -> str:
    """Embed an image so rendering works with any storage backend (local disk, S3, Blob)."""
    import base64

    with field_file.open("rb") as handle:
        return "data:image/jpeg;base64," + base64.b64encode(handle.read()).decode()
