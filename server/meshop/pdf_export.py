"""Export PDF local, sans bibliothèque externe et sans accès Internet."""

from __future__ import annotations

from typing import Any

PAGE_WIDTH = 595
PAGE_HEIGHT = 842
MARGIN = 40
LINE = 14


def build_courante_pdf(
    header: dict[str, Any],
    operation: dict[str, Any],
    entries: list[dict[str, Any]],
    exported_at: str,
) -> bytes:
    lines = _document_lines(header, operation, entries, exported_at)
    pages = _paginate(lines)
    return _render(pages, header, operation, exported_at)


def _document_lines(
    header: dict[str, Any],
    operation: dict[str, Any],
    entries: list[dict[str, Any]],
    exported_at: str,
) -> list[str]:
    lines = [
        "Main courante",
        f"{operation.get('reference', '')} · {operation.get('nom', '')} · {operation.get('type_operation', '')} · {operation.get('statut', '')}",
        f"Export du {exported_at}",
        "",
    ]
    if operation.get("type_operation") == "EXERCICE":
        lines.append("EXERCICE — ce document ne décrit pas une opération réelle.")
        lines.append("")
    if not entries:
        lines.append("Aucune entrée.")
        return lines
    for row in entries:
        marque = ""
        if row.get("correction_de_numero"):
            marque = f" · corrige le n° {row['correction_de_numero']}"
        elif row.get("corrige_par"):
            nums = ", ".join(str(num) for num in row["corrige_par"])
            marque = f" · corrigé par le n° {nums}"
        titre = row.get("titre") or ""
        description = "Entrée restreinte" if row.get("confidentialite") == "RESTREINTE" else (row.get("description") or "")
        lines.append(
            f"n° {row.get('numero')} · {row.get('date_fait', '')} · {row.get('categorie', '')} · {row.get('priorite', '')}{marque}"
        )
        lines.extend(_wrap(titre, 92))
        if description and description != titre:
            lines.extend(_wrap(description, 92))
        if row.get("motif_correction"):
            lines.extend(_wrap(f"Motif de correction : {row['motif_correction']}", 92))
        lines.append("")
    return lines


def _wrap(text: str, width: int) -> list[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        if len(trial) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _paginate(lines: list[str]) -> list[list[str]]:
    usable = PAGE_HEIGHT - 150
    per_page = max(1, usable // LINE)
    pages: list[list[str]] = []
    for index in range(0, len(lines), per_page):
        pages.append(lines[index:index + per_page])
    return pages or [[]]


def _header_lines(header: dict[str, Any]) -> list[str]:
    identite = " · ".join(
        part for part in (
            header.get("siren") and f"SIREN {header['siren']}",
            header.get("rna") and f"RNA {header['rna']}",
            header.get("agrement") and f"Agrément {header['agrement']}",
        ) if part
    )
    contacts = " · ".join(
        part for part in (header.get("telephone"), header.get("courriel"), header.get("site_web")) if part
    )
    lines = [
        header.get("nom_officiel") or header.get("nom") or "Structure locale",
        header.get("nom_court") or "",
        header.get("adresse") or "",
        contacts,
        identite,
        f"Signataire : {header['fonction_signataire']}" if header.get("fonction_signataire") else "",
    ]
    return [line for line in lines if line]


def _render(pages: list[list[str]], header: dict[str, Any], operation: dict[str, Any], exported_at: str) -> bytes:
    objects: list[bytes] = []

    def add(payload: bytes) -> int:
        objects.append(payload)
        return len(objects)

    font_id = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    page_ids: list[int] = []
    content_ids: list[int] = []
    total = len(pages)
    mention = header.get("mention_diffusion") or "Diffusion interne"
    for number, page_lines in enumerate(pages, start=1):
        stream = _page_stream(page_lines, header, mention, number, total, exported_at, operation)
        content_ids.append(add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"))
        page_ids.append(0)
    pages_id = len(objects) + len(pages) + 1
    for index, content_id in enumerate(content_ids):
        page_ids[index] = add(
            (
                f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
            ).encode("ascii")
        )
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    pages_obj = add(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii"))
    catalog_id = add(f"<< /Type /Catalog /Pages {pages_obj} 0 R >>".encode("ascii"))

    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for index, payload in enumerate(objects, start=1):
        offsets.append(sum(len(chunk) for chunk in chunks))
        chunks.append(f"{index} 0 obj\n".encode("ascii") + payload + b"\nendobj\n")
    xref = sum(len(chunk) for chunk in chunks)
    chunks.append(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    chunks.append(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        chunks.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    chunks.append(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n"
        ).encode("ascii")
    )
    return b"".join(chunks)


def _page_stream(
    lines: list[str],
    header: dict[str, Any],
    mention: str,
    number: int,
    total: int,
    exported_at: str,
    operation: dict[str, Any],
) -> bytes:
    commands = ["BT", "/F1 11 Tf"]
    y = PAGE_HEIGHT - MARGIN
    for line in _header_lines(header):
        commands.append(f"1 0 0 1 {MARGIN} {y} Tm ({_pdf_text(line)}) Tj")
        y -= LINE
    y -= 6
    commands.append(f"1 0 0 1 {MARGIN} {y} Tm ({_pdf_text('Main courante ' + str(operation.get('reference') or ''))}) Tj")
    y -= 18
    commands.append("/F1 10 Tf")
    for line in lines:
        commands.append(f"1 0 0 1 {MARGIN} {y} Tm ({_pdf_text(line)}) Tj")
        y -= LINE
    footer = f"{mention} · {exported_at} · page {number}/{total}"
    commands.append(f"1 0 0 1 {MARGIN} {MARGIN - 10} Tm ({_pdf_text(footer)}) Tj")
    commands.append("ET")
    return "\n".join(commands).encode("ascii")


def _pdf_text(value: str) -> str:
    encoded = str(value).encode("latin-1", "replace")
    out: list[str] = []
    for byte in encoded:
        if byte in (0x28, 0x29, 0x5C):
            out.append("\\" + chr(byte))
        elif byte < 32 or byte > 126:
            out.append(f"\\{byte:03o}")
        else:
            out.append(chr(byte))
    return "".join(out)
