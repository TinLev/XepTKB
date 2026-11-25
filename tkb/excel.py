"""Xuất TKB ra Excel, xuất/nhập file mẫu phân công."""
from __future__ import annotations

import re

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .model import TEACHER_PREF_KEYS, TEACHER_PREF_HEADERS, SHIFT_NAMES, all_classes, days_list, short_name, DEFAULT_TEACHER_PREFS, PREF_LABELS
from .solver import build_tables, evaluate

THIN = Side(style="thin", color="000000")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
HEAD_FILL = PatternFill("solid", fgColor="D9E2F3")
SHIFT_FILL = {"S": PatternFill("solid", fgColor="FFF2CC"), "C": PatternFill("solid", fgColor="E2EFDA")}
FIXED_FILL = PatternFill("solid", fgColor="EDEDED")
FONT = "Times New Roman"


def _f(size=11, bold=False, italic=False):
    return Font(name=FONT, size=size, bold=bold, italic=italic)


def _sheet_name(name, used):
    base = re.sub(r"[\[\]:*?/\\]", "", name)[:28] or "Sheet"
    s, i = base, 2
    while s.lower() in used:
        s = f"{base[:26]}_{i}"
        i += 1
    used.add(s.lower())
    return s


def _page(ws, landscape=True):
    ws.page_setup.orientation = "landscape" if landscape else "portrait"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5


def _title(ws, p, title, ncols, row=1):
    ws.cell(row, 1, p.get("school") or "").font = _f(12, True)
    ws.cell(row + 1, 1, title).font = _f(15, True)
    ws.merge_cells(start_row=row + 1, start_column=1, end_row=row + 1, end_column=ncols)
    ws.cell(row + 1, 1).alignment = CENTER
    ws.cell(row + 2, 1, f"Năm học {p.get('year', '')}").font = _f(11, italic=True)
    ws.merge_cells(start_row=row + 2, start_column=1, end_row=row + 2, end_column=ncols)
    ws.cell(row + 2, 1).alignment = CENTER
    return row + 4


def _box(ws, r, c, v, fill=None, bold=False, align=CENTER, size=11):
    cell = ws.cell(r, c, v)
    cell.border = BORDER
    cell.alignment = align
    cell.font = _f(size, bold)
    if fill:
        cell.fill = fill
    return cell


def _grid(ws, p, start, grid, cell_text):
    """Lưới 1 người/lớp: hàng = buổi × tiết, cột = thứ. Trả về dòng kế tiếp."""
    days = days_list(p)
    P = int(p["max_periods"])
    _box(ws, start, 1, "Buổi", HEAD_FILL, True)
    _box(ws, start, 2, "Tiết", HEAD_FILL, True)
    for j, d in enumerate(days):
        _box(ws, start, 3 + j, f"Thứ {d}", HEAD_FILL, True)
    r = start + 1
    for sh in ("S", "C"):
        ws.merge_cells(start_row=r, start_column=1, end_row=r + P - 1, end_column=1)
        for q in range(1, P + 1):
            _box(ws, r + q - 1, 1, SHIFT_NAMES[sh] if q == 1 else None, SHIFT_FILL[sh], True)
            _box(ws, r + q - 1, 2, q, SHIFT_FILL[sh])
            for j, d in enumerate(days):
                v = grid.get((d, sh, q))
                txt, fixed = cell_text(v) if v else ("", False)
                _box(ws, r + q - 1, 3 + j, txt, FIXED_FILL if fixed else None)
            ws.row_dimensions[r + q - 1].height = 30
        r += P
    ws.column_dimensions["A"].width = 8
    ws.column_dimensions["B"].width = 6
    for j in range(len(days)):
        ws.column_dimensions[get_column_letter(3 + j)].width = 18
    return r


def export(p: dict, lessons: list, path: str, parts=("summary", "pccm", "school", "classes", "teachers", "stats"),
           only_teachers=None, only_classes=None) -> None:
    by_c, by_t = build_tables(p, lessons)
    ev = evaluate(p, lessons)
    fixed_labels = {f["label"] for f in p["fixed"]}
    days = days_list(p)
    P = int(p["max_periods"])
    wb = Workbook()
    wb.active.title = "_trong"
    used = {"_trong"}

    # 1. TKB tổng hợp giáo viên (1 bảng)
    if "summary" in parts:
        ws = wb.create_sheet(_sheet_name("TKB giáo viên", used))
        ncol = 2 + len(days) * 2 * P
        r = _title(ws, p, "THỜI KHÓA BIỂU GIÁO VIÊN", min(ncol, 20))
        _box(ws, r, 1, "STT", HEAD_FILL, True)
        _box(ws, r, 2, "Giáo viên", HEAD_FILL, True)
        ws.merge_cells(start_row=r, start_column=1, end_row=r + 2, end_column=1)
        ws.merge_cells(start_row=r, start_column=2, end_row=r + 2, end_column=2)
        col = 3
        for d in days:
            ws.merge_cells(start_row=r, start_column=col, end_row=r, end_column=col + 2 * P - 1)
            _box(ws, r, col, f"Thứ {d}", HEAD_FILL, True)
            for sh in ("S", "C"):
                ws.merge_cells(start_row=r + 1, start_column=col, end_row=r + 1, end_column=col + P - 1)
                _box(ws, r + 1, col, SHIFT_NAMES[sh], SHIFT_FILL[sh], True)
                for q in range(1, P + 1):
                    _box(ws, r + 2, col + q - 1, q, SHIFT_FILL[sh])
                    ws.column_dimensions[get_column_letter(col + q - 1)].width = 6.5
                col += P
        for rr in (r, r + 1):
            for cc in range(1, col):
                ws.cell(rr, cc).border = BORDER
        row = r + 3
        for i, t in enumerate(p["teachers"], 1):
            _box(ws, row, 1, i)
            _box(ws, row, 2, t["name"], align=LEFT)
            col = 3
            g = by_t.get(t["name"], {})
            for d in days:
                for sh in ("S", "C"):
                    for q in range(1, P + 1):
                        v = g.get((d, sh, q))
                        txt = ""
                        if v:
                            txt = v[1] or v[0]
                        _box(ws, row, col, txt, size=9)
                        col += 1
            ws.row_dimensions[row].height = 20
            row += 1
        ws.column_dimensions["A"].width = 5
        ws.column_dimensions["B"].width = 22
        ws.freeze_panes = ws.cell(r + 3, 3)
        ws.cell(row + 1, 2, "Ô ghi tên lớp giáo viên dạy; ô 'SH lớp…' là tiết sinh hoạt.").font = _f(10, italic=True)
        _page(ws)

    # 1b. Bảng phân công chuyên môn (giống mẫu PCCM)
    if "pccm" in parts:
        _pccm_sheet(wb.create_sheet(_sheet_name("PCCM", used)), p)

    # 2. TKB toàn trường
    if "school" in parts:
        ws = wb.create_sheet(_sheet_name("TKB toàn trường", used))
        classes = [c for c, _, _ in all_classes(p)]
        r = _title(ws, p, "THỜI KHÓA BIỂU TOÀN TRƯỜNG", min(3 + len(classes), 20))
        for j, h in enumerate(["Thứ", "Buổi", "Tiết"]):
            _box(ws, r, 1 + j, h, HEAD_FILL, True)
        for j, c in enumerate(classes):
            _box(ws, r, 4 + j, c, HEAD_FILL, True)
            ws.column_dimensions[get_column_letter(4 + j)].width = 13
        row = r + 1
        for d in days:
            ws.merge_cells(start_row=row, start_column=1, end_row=row + 2 * P - 1, end_column=1)
            for sh in ("S", "C"):
                ws.merge_cells(start_row=row, start_column=2, end_row=row + P - 1, end_column=2)
                for q in range(1, P + 1):
                    _box(ws, row, 1, f"Thứ {d}" if (sh == "S" and q == 1) else None, HEAD_FILL, True)
                    _box(ws, row, 2, SHIFT_NAMES[sh] if q == 1 else None, SHIFT_FILL[sh], True)
                    _box(ws, row, 3, q, SHIFT_FILL[sh])
                    for j, c in enumerate(classes):
                        v = by_c.get(c, {}).get((d, sh, q))
                        txt = f"{v[0]}\n{short_name(v[1])}" if v and v[1] else (v[0] if v else "")
                        _box(ws, row, 4 + j, txt, FIXED_FILL if v and v[0] in fixed_labels else None, size=9)
                    ws.row_dimensions[row].height = 28
                    row += 1
        ws.column_dimensions["A"].width = 7
        ws.column_dimensions["B"].width = 7
        ws.column_dimensions["C"].width = 5
        ws.freeze_panes = ws.cell(r + 1, 4)
        _page(ws)

    # 3. TKB từng lớp (cùng 1 sheet, mỗi lớp 1 trang)
    if "classes" in parts:
        ws = wb.create_sheet(_sheet_name("TKB từng lớp", used))
        row = 1
        for c, g, ms in all_classes(p):
            if only_classes and c not in only_classes:
                continue
            gv = next((t["name"] for t in p["teachers"] if t.get("gvcn") == c), "")
            row = _title(ws, p, f"THỜI KHÓA BIỂU LỚP {c}", 2 + len(days), row)
            ws.cell(row - 1, 1, f"GV chủ nhiệm: {gv}    ·    Học chính buổi {SHIFT_NAMES[ms].lower()}").font = _f(11)
            row = _grid(ws, p, row, by_c.get(c, {}),
                        lambda v: (f"{v[0]}\n{short_name(v[1])}" if v[1] else v[0], v[0] in fixed_labels))
            ws.row_breaks.append(_brk(row))
            row += 2
        _page(ws, landscape=False)

    # 4. Mỗi giáo viên 1 sheet
    if "teachers" in parts:
        for t in p["teachers"]:
            if only_teachers and t["name"] not in only_teachers:
                continue
            ws = wb.create_sheet(_sheet_name(t["name"], used))
            st = ev["stats"].get(t["name"], {})
            row = _title(ws, p, f"THỜI KHÓA BIỂU GIÁO VIÊN: {t['name'].upper()}", 2 + len(days))
            info = f"Tổng: {st.get('periods', 0)} tiết/tuần · {st.get('sessions', 0)} buổi lên trường"
            if t.get("gvcn"):
                info += f" · Chủ nhiệm lớp {t['gvcn']}"
            ws.cell(row - 1, 1, info).font = _f(11)
            _grid(ws, p, row, by_t.get(t["name"], {}),
                  lambda v: (f"{v[0]}\n{v[1]}" if v[1] else v[0], not v[1]))
            _page(ws, landscape=False)

    # 5. Thống kê + nguyện vọng chưa đạt
    if "stats" in parts:
        ws = wb.create_sheet(_sheet_name("Thống kê", used))
        r = _title(ws, p, "THỐNG KÊ GIÁO VIÊN", 8)
        heads = ["STT", "Giáo viên", "Chủ nhiệm", "Số tiết/tuần", "Số ngày lên trường", "Số buổi lên trường",
                 "Số ngày dạy 2 buổi", "Nguyện vọng chưa đáp ứng"]
        widths = [5, 24, 10, 11, 11, 12, 11, 60]
        for j, (h, w) in enumerate(zip(heads, widths)):
            _box(ws, r, 1 + j, h, HEAD_FILL, True)
            ws.column_dimensions[get_column_letter(1 + j)].width = w
        by_iss = {}
        for t, k, det in ev["issues"]:
            by_iss.setdefault(t, []).append(f"{PREF_LABELS.get(k, k)} – {det}")
        for i, t in enumerate(p["teachers"], 1):
            st = ev["stats"].get(t["name"], {})
            vals = [i, t["name"], t.get("gvcn", ""), st.get("periods", 0), st.get("days", 0), st.get("sessions", 0),
                    st.get("both_days", 0), "\n".join(by_iss.get(t["name"], [])) or "Đáp ứng đủ"]
            for j, v in enumerate(vals):
                _box(ws, r + i, 1 + j, v, align=LEFT if j in (1, 7) else CENTER, size=10)
        _page(ws)
    if len(wb.sheetnames) > 1 and wb.sheetnames[0] == "_trong":
        del wb["_trong"]
    wb.save(path)


def _brk(row):
    from openpyxl.worksheet.pagebreak import Break
    return Break(id=row)


# ------------------------------------------------------------------ file mẫu
def export_template(p: dict, path: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "GiaoVien"
    keys = TEACHER_PREF_KEYS
    heads = (["Họ tên", "Chủ nhiệm lớp"] + [TEACHER_PREF_HEADERS[k].replace("\n", " ") + " (x)" for k in keys]
             + ["Lịch bận (VD: 2S, 4C)"])
    for j, h in enumerate(heads):
        _box(ws, 1, 1 + j, h, HEAD_FILL, True)
        ws.column_dimensions[get_column_letter(1 + j)].width = 16 if j else 26
    ws.row_dimensions[1].height = 45
    for i, t in enumerate(p["teachers"], 2):
        ws.cell(i, 1, t["name"])
        ws.cell(i, 2, t.get("gvcn", ""))
        for j, k in enumerate(keys):
            ws.cell(i, 3 + j, "x" if t["prefs"].get(k) else "")
        ws.cell(i, 3 + len(keys), ", ".join(t.get("busy", [])))
    ws2 = wb.create_sheet("PhanCong")
    for j, h in enumerate(["Họ tên giáo viên", "Môn", "Các lớp (cách nhau dấu phẩy)"]):
        _box(ws2, 1, 1 + j, h, HEAD_FILL, True)
    ws2.column_dimensions["A"].width = 26
    ws2.column_dimensions["B"].width = 16
    ws2.column_dimensions["C"].width = 50
    for i, a in enumerate(p["assign"], 2):
        ws2.cell(i, 1, a["teacher"])
        ws2.cell(i, 2, a["subject"])
        ws2.cell(i, 3, ", ".join(a["classes"]))
    ws3 = wb.create_sheet("HuongDan")
    for i, line in enumerate([
        "Sheet GiaoVien: mỗi dòng 1 giáo viên. Đánh 'x' vào nguyện vọng của giáo viên.",
        "Lịch bận: Thứ + S (sáng) hoặc C (chiều), ví dụ '2S, 4C' = bận sáng thứ 2 và chiều thứ 4.",
        "Sheet PhanCong: mỗi dòng 1 giáo viên – 1 môn – các lớp dạy.",
        "Tên môn phải giống tên môn trong tab Môn học. Tên lớp phải giống tab Trường & lớp (VD: 6A1).",
    ], 1):
        ws3.cell(i, 1, line)
    ws3.column_dimensions["A"].width = 100
    wb.save(path)


def import_template(path: str):
    """Đọc file mẫu. Trả về (teachers, assign)."""
    wb = load_workbook(path, data_only=True)
    teachers, assign = [], []
    from .model import parse_busy
    keys = TEACHER_PREF_KEYS
    if "GiaoVien" in wb.sheetnames:
        for row in wb["GiaoVien"].iter_rows(min_row=2, values_only=True):
            if not row or not row[0] or not str(row[0]).strip():
                continue
            row = list(row) + [None] * 20
            head = [str(h or "") for h in next(wb["GiaoVien"].iter_rows(max_row=1, values_only=True))]
            prefs = dict(DEFAULT_TEACHER_PREFS)
            for k in keys:   # tìm cột theo tiêu đề để đọc được cả file mẫu cũ
                lab = TEACHER_PREF_HEADERS[k].replace("\n", " ")
                col = next((ci for ci, h in enumerate(head) if h.startswith(lab)), None)
                if col is not None:
                    prefs[k] = bool(row[col] and str(row[col]).strip())
            bcol = next((ci for ci, h in enumerate(head) if h.startswith("Lịch bận")), 9)
            teachers.append({"name": str(row[0]).strip(), "gvcn": str(row[1] or "").strip(),
                             "prefs": prefs, "busy": parse_busy(str(row[bcol] or ""))})
    if "PhanCong" in wb.sheetnames:
        for row in wb["PhanCong"].iter_rows(min_row=2, values_only=True):
            if not row or not row[0] or not row[1]:
                continue
            cls = [c.strip() for c in str(row[2] or "").replace(";", ",").split(",") if c.strip()]
            assign.append({"teacher": str(row[0]).strip(), "subject": str(row[1]).strip(), "classes": cls})
    return teachers, assign


def pccm_text(p: dict, teacher: str):
    """'Ngữ văn 9/10, 9/11 (8); 6/10 (4) – GDCD 9/6, 9/7 (2)' và tổng số tiết."""
    from .solver import Ctx
    ctx = Ctx(p)
    grade_classes = {g["name"]: g["classes"] for g in p["grades"]}
    parts, total = [], 0
    for subj in p["subjects"]:
        cls = [c for a in p["assign"] if a["teacher"] == teacher and a["subject"] == subj["name"]
               for c in a["classes"] if c in ctx.cls_grade]
        if not cls:
            continue
        by_g = {}
        for c in cls:
            by_g.setdefault(ctx.cls_grade[c], []).append(c)
        segs = []
        for g in sorted(by_g, reverse=True):
            cs = [c for c in grade_classes[g] if c in by_g[g]]
            n = sum(ctx.n_periods(c, subj["name"]) for c in cs)
            total += n
            label = f"Khối {g}" if len(cs) == len(grade_classes[g]) and len(cs) > 1 else ", ".join(cs)
            segs.append(f"{label} ({n})")
        parts.append(f"{subj['name']} " + "; ".join(segs))
    return " – ".join(parts), total


def _pccm_sheet(ws, p):
    ncol = 6
    ws.cell(1, 1, p.get("school") or "").font = _f(12, True)
    ws.cell(2, 1, "PHÂN CÔNG CHUYÊN MÔN").font = _f(15, True)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncol)
    ws.cell(2, 1).alignment = CENTER
    ws.cell(3, 1, f"Năm học {p.get('year', '')}").font = _f(11, italic=True)
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=ncol)
    ws.cell(3, 1).alignment = CENTER
    heads = ["TT", "Họ và tên giáo viên", "Chủ nhiệm", "Phân công dạy môn/lớp (số tiết/tuần)", "Tiết dạy/tuần", "Ghi chú"]
    widths = [5, 26, 10, 70, 9, 16]
    r = 5
    for j, (h, w) in enumerate(zip(heads, widths)):
        _box(ws, r, 1 + j, h, HEAD_FILL, True)
        ws.column_dimensions[get_column_letter(1 + j)].width = w
    ws.row_dimensions[r].height = 32
    total = 0
    for i, t in enumerate(p["teachers"], 1):
        txt, n = pccm_text(p, t["name"])
        total += n
        vals = [i, t["name"], t.get("gvcn", ""), txt, n, ""]
        for j, v in enumerate(vals):
            _box(ws, r + i, 1 + j, v, align=LEFT if j in (1, 3) else CENTER, size=11)
        ws.row_dimensions[r + i].height = max(20, 16 * (1 + len(txt) // 75))
    end = r + len(p["teachers"]) + 1
    _box(ws, end, 1, "", HEAD_FILL)
    _box(ws, end, 2, "Tổng cộng", HEAD_FILL, True, LEFT)
    for j in (3, 4, 6):
        _box(ws, end, j, "", HEAD_FILL)
    _box(ws, end, 5, total, HEAD_FILL, True)
    ws.cell(end + 2, 2, "Người lập bảng").font = _f(11, True)
    ws.cell(end + 2, 4, "HIỆU TRƯỞNG").font = _f(11, True)
    ws.cell(end + 2, 4).alignment = Alignment(horizontal="right")
    ws.cell(end + 3, 2, "Ghi chú: số tiết HĐTN chỉ tính tiết xếp trên TKB (chưa gồm chào cờ, sinh hoạt lớp).").font = _f(10, italic=True)
    ws.freeze_panes = ws.cell(r + 1, 3)
    _page(ws, landscape=False)


SHORT = {"Ngữ văn": "Văn", "Lịch sử": "Sử", "Địa lí": "Địa", "Vật lí": "Lý", "Hóa học": "Hóa", "Sinh học": "Sinh",
         "Tiếng Anh": "Anh", "Tin học": "Tin", "Công nghệ": "CN", "Thể dục": "TD", "Âm nhạc": "Nhạc",
         "Mĩ thuật": "MT", "GDCD": "GDCD", "GDĐP": "GDĐP", "HĐTN": "HĐTN", "Toán": "Toán"}


def pccm_school_text(p: dict, teacher: str):
    """Kiểu ghi của trường: 'Văn 9-10,11(8)_6-10(4); GDCD 9-6,7(2)'."""
    from .solver import Ctx
    ctx = Ctx(p)
    gc = {g["name"]: g["classes"] for g in p["grades"]}
    parts, total = [], 0
    for subj in p["subjects"]:
        cls = [c for a in p["assign"] if a["teacher"] == teacher and a["subject"] == subj["name"]
               for c in a["classes"] if c in ctx.cls_grade]
        if not cls:
            continue
        by_g = {}
        for c in cls:
            by_g.setdefault(ctx.cls_grade[c], []).append(c)
        segs = []
        for g in sorted(by_g, reverse=True):
            cs = [c for c in gc[g] if c in by_g[g]]
            n = sum(ctx.n_periods(c, subj["name"]) for c in cs)
            total += n
            if len(cs) == len(gc[g]) and len(cs) > 1:
                segs.append(f"{g}({n})")
            else:
                nums = ",".join(re.split(r"[/A-Za-z]", c)[-1] for c in cs)
                segs.append(f"{g}-{nums}({n})")
        parts.append(f"{SHORT.get(subj['name'], subj['name'])} " + "_".join(segs))
    return "; ".join(parts), total


def export_pccm(p: dict, path: str) -> None:
    """PCCM kỳ mới theo mẫu của trường."""
    wb = Workbook()
    ws = wb.active
    ws.title = "PCCM"
    heads = ["TT", "Họ và tên giáo viên", "Kiêm nhiệm", "Môn đào tạo", "Chủ nhiệm lớp",
             "Phân công dạy môn/lớp", "Tiết dạy", "Tiết giảm (CN + KN)", "Tổng", "Thừa(+)/ Thiếu(-)", "Ghi chú"]
    widths = [5, 26, 10, 14, 10, 62, 8, 10, 8, 10, 14]
    n = len(heads)
    ws.cell(1, 1, p.get("school") or "").font = _f(12, True)
    ws.cell(2, 1, "PHÂN CÔNG CHUYÊN MÔN").font = _f(15, True)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
    ws.cell(2, 1).alignment = CENTER
    ws.cell(3, 1, f"Năm học {p.get('year', '')}").font = _f(11, italic=True)
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=n)
    ws.cell(3, 1).alignment = CENTER
    r = 5
    for j, (h, w) in enumerate(zip(heads, widths)):
        _box(ws, r, 1 + j, h, HEAD_FILL, True)
        ws.column_dimensions[get_column_letter(1 + j)].width = w
    ws.row_dimensions[r].height = 36
    tot = 0
    for i, t in enumerate(p["teachers"], 1):
        txt, load = pccm_school_text(p, t["name"])
        red = int(t.get("kn") or 0) + (4 if t.get("gvcn") else 0)
        tot += load
        mon = ", ".join(x for x in [t.get("subj1"), t.get("subj2")] if x) or ", ".join(t.get("subjects", [])[:2])
        vals = [i, t["name"], t.get("role", ""), mon, t.get("gvcn", ""), txt, load, red or "", load + red,
                load + red - 19, ""]
        for j, v in enumerate(vals):
            _box(ws, r + i, 1 + j, v, align=LEFT if j in (1, 5) else CENTER, size=11)
        ws.row_dimensions[r + i].height = max(20, 16 * (1 + len(txt) // 60))
    end = r + len(p["teachers"]) + 1
    for j in range(1, n + 1):
        _box(ws, end, j, "", HEAD_FILL)
    _box(ws, end, 2, "Tổng cộng", HEAD_FILL, True, LEFT)
    _box(ws, end, 7, tot, HEAD_FILL, True)
    ws.cell(end + 2, 2, "Người lập bảng").font = _f(11, True)
    ws.cell(end + 2, 9, "HIỆU TRƯỞNG").font = _f(11, True)
    ws.cell(end + 3, 2, "Định mức 19 tiết/tuần. Tiết giảm: chủ nhiệm 4 tiết + kiêm nhiệm theo PCCM kỳ trước.").font = _f(10, italic=True)
    ws.freeze_panes = ws.cell(r + 1, 3)
    _page(ws)
    wb.save(path)


def export_school(p, lessons, path):
    export(p, lessons, path, parts=("school", "summary", "classes", "stats"))


def export_teacher(p, lessons, name, path):
    export(p, lessons, path, parts=("teachers",), only_teachers=[name])


def export_all_teachers(p, lessons, path):
    export(p, lessons, path, parts=("teachers",))


def export_class(p, lessons, cls, path):
    export(p, lessons, path, parts=("classes",), only_classes=[cls])
