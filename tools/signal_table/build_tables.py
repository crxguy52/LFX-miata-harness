"""Step 2: split the signal list into page columns and emit KiCad table S-expressions."""

import logging

from .read_signal_list import SignalList
from .utilities import escape_sexpr_string, generated_uuid

log = logging.getLogger(__name__)


def _fmt(x: float) -> str:
    """KiCad-style number: up to 4 decimals, no trailing zeros."""
    return f"{x:.4f}".rstrip("0").rstrip(".")


def _color(layout: dict, indent: int) -> str:
    """`(color r g b a)` line for fonts/strokes, or "" to use the KiCad theme colour."""
    rgba = layout.get("color")
    if not rgba:
        return ""
    return "\t" * indent + f"(color {' '.join(_fmt(v) for v in rgba)})\n"


def split_rows(rows: list[list[str]], first_signals: list) -> list[list[list[str]]]:
    """Split rows into tables, each starting at a configured signal number."""
    starts = []
    signals = [r[0] for r in rows]
    for sig in first_signals:
        sig = str(sig)
        if sig not in signals:
            raise ValueError(f"Table start signal {sig} not found in the spreadsheet")
        starts.append(signals.index(sig))
    if starts != sorted(starts) or starts[0] != 0:
        raise ValueError(f"table_first_signals must be increasing and start at the first "
                         f"signal ({signals[0]}); got {first_signals}")
    bounds = starts + [len(rows)]
    return [rows[a:b] for a, b in zip(bounds[:-1], bounds[1:])]


def column_widths(header: list[str], rows: list[list[str]], layout: dict) -> list[float]:
    """Estimate column widths from the longest string in each column."""
    char_w = layout["char_width_ratio"] * layout["font_size"]
    pad = 2 * layout["cell_margin"]
    if len(layout["min_column_widths"]) != len(header):
        raise ValueError(f"min_column_widths has {len(layout['min_column_widths'])} entries but "
                         f"the spreadsheet has {len(header)} columns ({header}); update the yaml")
    widths = []
    for col, min_w in enumerate(layout["min_column_widths"]):
        longest = max(len(r[col]) for r in [header] + rows)
        widths.append(max(min_w, longest * char_w + pad))
    return widths


def _cell(text: str, x: float, y: float, w: float, h: float, layout: dict, bold: bool,
          cell_uuid: str) -> str:
    m = _fmt(layout["cell_margin"])
    s = _fmt(layout["font_size"])
    bold_line = "\t\t\t\t\t\t(bold yes)\n" if bold else ""
    return (
        f'\t\t\t(table_cell "{escape_sexpr_string(text)}"\n'
        f"\t\t\t\t(exclude_from_sim no)\n"
        f"\t\t\t\t(at {_fmt(x)} {_fmt(y)} 0)\n"
        f"\t\t\t\t(size {_fmt(w)} {_fmt(h)})\n"
        f"\t\t\t\t(margins {m} {m} {m} {m})\n"
        f"\t\t\t\t(span 1 1)\n"
        f"\t\t\t\t(fill\n\t\t\t\t\t(type none)\n\t\t\t\t)\n"
        f"\t\t\t\t(effects\n"
        f"\t\t\t\t\t(font\n\t\t\t\t\t\t(size {s} {s})\n{bold_line}{_color(layout, 6)}\t\t\t\t\t)\n"
        f"\t\t\t\t\t(justify left top)\n"
        f"\t\t\t\t)\n"
        f'\t\t\t\t(uuid "{cell_uuid}")\n'
        f"\t\t\t)\n"
    )


def table_sexpr(header: list[str], rows: list[list[str]], x0: float, y0: float,
                widths: list[float], layout: dict, uuid_ns: str, table_idx: int) -> str:
    h = layout["row_height"]
    all_rows = [header] + rows
    stroke = ("\t\t\t(stroke\n\t\t\t\t(width 0)\n\t\t\t\t(type solid)\n"
              f"{_color(layout, 4)}\t\t\t)\n")
    out = [
        "\t(table\n",
        f"\t\t(column_count {len(widths)})\n",
        "\t\t(border\n\t\t\t(external yes)\n\t\t\t(header yes)\n", stroke, "\t\t)\n",
        "\t\t(separators\n\t\t\t(rows yes)\n\t\t\t(cols yes)\n", stroke, "\t\t)\n",
        f"\t\t(column_widths {' '.join(_fmt(w) for w in widths)})\n",
        f"\t\t(row_heights {' '.join(_fmt(h) for _ in all_rows)})\n",
        "\t\t(cells\n",
    ]
    for r, row in enumerate(all_rows):
        x = x0
        is_header = r == 0
        for c, (text, w) in enumerate(zip(row, widths)):
            out.append(_cell(text, x, y0 + r * h, w, h, layout,
                             bold=is_header and layout["header_bold"],
                             cell_uuid=generated_uuid(uuid_ns, "table", table_idx, r, c)))
            x += w
    out += ["\t\t)\n", "\t)\n"]
    return "".join(out)


def rev_text_sexpr(title: str, x: float, y: float, layout: dict, text_uuid: str) -> str:
    s = _fmt(layout["font_size"])
    return (
        f'\t(text "{escape_sexpr_string(title)}"\n'
        f"\t\t(exclude_from_sim no)\n"
        f"\t\t(at {_fmt(x)} {_fmt(y)} 0)\n"
        f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {s} {s})\n\t\t\t\t(bold yes)\n"
        f"{_color(layout, 4)}\t\t\t)\n"
        f"\t\t\t(justify left bottom)\n\t\t)\n"
        f'\t\t(uuid "{text_uuid}")\n'
        f"\t)\n"
    )


def build_tables(signals: SignalList, cfg: dict) -> tuple[str, int]:
    """Return (S-expression text for all tables + rev title, number of data rows emitted)."""
    layout = cfg["layout"]
    chunks = split_rows(signals.rows, cfg["table_first_signals"])

    parts = []
    x = layout["origin_x"]
    y = layout["origin_y"]
    parts.append(rev_text_sexpr(signals.title, x, y - layout["rev_text_offset_y"], layout,
                                cfg["rev_text_uuid"]))
    emitted = 0
    for i, chunk in enumerate(chunks):
        widths = column_widths(signals.header, chunk, layout)
        parts.append(table_sexpr(signals.header, chunk, x, y, widths, layout,
                                 cfg["rev_text_uuid"], i))
        height = (len(chunk) + 1) * layout["row_height"]
        log.info("Table %d: signals %s..%s, %d rows, x=[%.1f, %.1f] y=[%.1f, %.1f], "
                 "column widths %s", i + 1, chunk[0][0], chunk[-1][0], len(chunk),
                 x, x + sum(widths), y, y + height, [round(w, 1) for w in widths])
        x += sum(widths) + layout["table_gap"]
        emitted += len(chunk)
    return "".join(parts), emitted
