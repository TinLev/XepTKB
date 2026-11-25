"""Đọc file của trường: danh sách GV chủ nhiệm (Word/Excel) và PCCM kỳ cũ (Excel)."""
from __future__ import annotations

import difflib
import re
import unicodedata
import zipfile
from html import unescape

from openpyxl import load_workbook

CLASS_RE = re.compile(r"^\s*([6-9])\s*[/A-Za-z]\s*(\d{1,2})\s*$")

# Tên môn chuẩn và các cách viết tắt thường gặp trong PCCM
SUBJECT_ALIASES = [
    ("HĐTN", ["hđtn", "hdtn", "trải nghiệm", "trai nghiem"]),
    ("GDĐP", ["gdđp", "gddp", "địa phương"]),
    ("GDCD", ["gdcd", "cdân", "cdan", "công dân", "cong dan", "cd"]),
    ("Ngữ văn", ["ngữ văn", "văn", "van"]),
    ("Lịch sử", ["lịch sử", "sử", "su"]),
    ("Địa lí", ["địa lí", "địa lý", "địa", "dia"]),
    ("Toán", ["toán", "toan"]),
    ("Vật lí", ["vật lí", "vật lý", "lí", "lý", "ly"]),
    ("Hóa học", ["hóa học", "hoá học", "hóa", "hoá", "hoa"]),
    ("Sinh học", ["sinh học", "sinh"]),
    ("Tiếng Anh", ["tiếng anh", "anh"]),
    ("Tin học", ["tin học", "tin"]),
    ("Công nghệ", ["công nghệ", "cônghệ", "cong nghe", "cn"]),
    ("Thể dục", ["thể dục", "gdtc", "td"]),
    ("Âm nhạc", ["âm nhạc", "anhạc", "nhạc", "an"]),
    ("Mĩ thuật", ["mĩ thuật", "mỹ thuật", "mt"]),
]
MAIN_SUBJECTS = {"Ngữ văn", "Toán", "Tiếng Anh", "Vật lí", "Hóa học", "Sinh học", "Lịch sử", "Địa lí"}


def _nfc(s) -> str:
    return unicodedata.normalize("NFC", str(s or "")).strip()


def norm_subject(word: str):
    w = _nfc(word).lower().strip(" .-_:")
    if not w:
        return None
    for name, al in SUBJECT_ALIASES:
        if w in al:
            return name
    for name, al in SUBJECT_ALIASES:            # bắt đầu bằng (VD 'hóa9')
        for a in al:
            if len(a) >= 2 and w.startswith(a) and len(w) - len(a) <= 2:
                return name
    return None


def title_name(s: str) -> str:
    s = re.sub(r"\s+", " ", _nfc(s))
    return " ".join(w[:1].upper() + w[1:].lower() for w in s.split(" ")) if s.isupper() else s


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", _nfc(s).lower()).replace("đ", "d")
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def match_name(name: str, candidates: list):
    """Ghép tên gần giống (VD 'Dương Vũ Như Chúc' ~ 'Dương Thị Như Chúc'). Trả về (tên, chắc chắn?)."""
    if name in candidates:
        return name, True
    f = _fold(name)
    for c in candidates:
        if _fold(c) == f:
            return c, True
    best, score = None, 0.0
    for c in candidates:
        fc = _fold(c)
        if fc.split()[-1:] != f.split()[-1:]:
            continue
        r = difflib.SequenceMatcher(None, f, fc).ratio()
        if r > score:
            best, score = c, r
    if best and score >= 0.8:
        return best, False
    return None, False


def class_name(grade: str, num: str, style: str = "/") -> str:
    return f"{grade}/{int(num)}" if style == "/" else f"{grade}A{int(num)}"


# ------------------------------------------------------------------ file chủ nhiệm
def _docx_tokens(path):
    x = zipfile.ZipFile(path).read("word/document.xml").decode("utf8")
    out = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", x, flags=re.S):
        t = "".join(re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", para, flags=re.S))
        t = _nfc(unescape(t))
        if t:
            out.append(t)
    return out


def _xlsx_tokens(path):
    wb = load_workbook(path, data_only=True)
    out = []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for v in row:
                if v is not None and _nfc(v):
                    out.append(_nfc(v))
    return out


def read_gvcn(path: str) -> dict:
    """Trả về {"classes": {khối: [lớp]}, "shift": {khối: 'S'/'C'}, "gvcn": {lớp: tên}, "issues": [...]}."""
    toks = _docx_tokens(path) if path.lower().endswith(".docx") else _xlsx_tokens(path)
    shift = None
    res = {"classes": {}, "shift": {}, "gvcn": {}, "issues": []}
    prev_name = None
    for t in toks:
        u = t.upper()
        if "SÁNG" in u and len(t) < 30:
            shift = "S"
            continue
        if "CHIỀU" in u and len(t) < 30:
            shift = "C"
            continue
        m = CLASS_RE.match(t)
        if m:
            g, n = m.group(1), m.group(2)
            c = class_name(g, n, "/" if "/" in t else "A")
            res["classes"].setdefault(g, [])
            if c not in res["classes"][g]:
                res["classes"][g].append(c)
            if shift:
                if res["shift"].get(g, shift) != shift:
                    res["issues"].append(f"Khối {g} có lớp ghi ở cả khối sáng và khối chiều.")
                res["shift"][g] = shift
            if prev_name:
                if c in res["gvcn"]:
                    res["issues"].append(f"Lớp {c} có 2 GV chủ nhiệm: {res['gvcn'][c]} và {prev_name}.")
                res["gvcn"][c] = prev_name
            prev_name = None
            continue
        words = t.split()
        if len(words) >= 2 and re.fullmatch(r"[^\d/]+", t) and "KHỐI" not in u and "STT" not in u \
                and "HỌ VÀ TÊN" not in u and "CHỦ NHIỆM" not in u and "NĂM HỌC" not in u:
            prev_name = title_name(t)
    for g in res["classes"]:
        res["classes"][g].sort(key=lambda c: int(re.findall(r"\d+", c)[-1]))
        if g not in res["shift"]:
            res["issues"].append(f"Không thấy khối {g} học buổi sáng hay chiều, hãy chọn tay.")
    return res


# ------------------------------------------------------------------ PCCM kỳ cũ
def read_periods(path: str) -> dict:
    """Bảng số tiết/tuần: {nhãn cột: {môn: {khối: n}}} (VD '9 tuần đầu', '9 tuần sau')."""
    wb = load_workbook(path, data_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        for i, r in enumerate(rows):
            # dòng tiêu đề khối: có các số 6,7,8,9 liên tiếp
            vals = [_nfc(v) for v in r]
            idx = [j for j in range(len(vals) - 3) if vals[j:j + 4] == ["6", "7", "8", "9"]]
            if not idx:
                continue
            groups = []
            for j in idx:
                label = ""
                if i > 0:
                    for k in range(j, -1, -1):
                        if _nfc(rows[i - 1][k]):
                            label = _nfc(rows[i - 1][k])
                            break
                groups.append((label or f"Cột {len(groups) + 1}", j))
            for label, j in groups:
                table = {}
                for r2 in rows[i + 1:]:
                    subj = next((norm_subject(v) for v in r2[:j] if v and norm_subject(v)), None)
                    if not subj:
                        continue
                    try:
                        table[subj] = {g: int(r2[j + k] or 0) for k, g in enumerate("6789")}
                    except (TypeError, ValueError):
                        continue
                if table:
                    out[label] = table
            if out:
                return out
    return out


SEG_RE = re.compile(r"(?P<subj>[^\W\d_][^\d()_;,]*?)?\s*[-.:]?\s*(?P<g>[6-9])(?P<rest>[^()]*?)\(\s*(?P<n>\d+)\s*\)")


def parse_assign_text(text: str, default_subject: str | None, grade_classes: dict, periods: dict):
    """'Văn 9-10,11(8)_6- 10(4)_CD9-6,7(2)' -> [(môn, [lớp])], [cảnh báo]."""
    items, warns = [], []
    subj = default_subject
    style = "/" if any("/" in c for cs in grade_classes.values() for c in cs) else "A"
    for m in SEG_RE.finditer(_nfc(text)):
        sw = (m.group("subj") or "").strip(" -_.;,")
        if sw:
            ns = norm_subject(sw.split()[-1]) or norm_subject(sw)
            if ns:
                subj = ns
            else:
                warns.append(f"không hiểu tên môn '{sw}'")
        g0, rest0, n = m.group("g"), m.group("rest"), int(m.group("n"))
        if not subj:
            warns.append(f"không rõ môn ở đoạn '{m.group(0).strip()}'")
            continue
        # 'HĐTN 6-11;9-10(6)' hoặc '6-8,9-8(6)': nhiều khối trong 1 ngoặc
        pieces = re.split(r"[;_]|,(?=\s*[6-9]\s*-)", g0 + rest0)
        parts = []
        for k, pc in enumerate(pieces):
            mm = re.match(r"^\s*([6-9])(.*)$", pc)
            if mm and (k == 0 or re.match(r"^\s*[-.]", mm.group(2))):
                parts.append([mm.group(1), mm.group(2)])
            elif parts:
                parts[-1][1] += "," + pc
        total = 0
        chosen_all = []
        for g, rest in parts:
            nums = re.findall(r"\d+", rest)
            cands = []
            if not nums:
                cands.append(list(grade_classes.get(g, [])))
            else:
                cands.append([class_name(g, x, style) for x in nums])
                if rest.lstrip().startswith(","):          # 'Văn-6,7' = khối 6 lớp 6,7
                    cands.append([class_name(g, x, style) for x in [g] + nums])
            per = periods.get(subj, {}).get(g, 0)
            want = n if len(parts) == 1 else None
            chosen = next((c for c in cands if want and per and len(c) * per == want), cands[0])
            bad = [c for c in chosen if c not in grade_classes.get(g, [])]
            if bad:
                warns.append(f"{subj}: lớp {', '.join(bad)} không có")
                chosen = [c for c in chosen if c not in bad]
            total += len(chosen) * per
            chosen_all += chosen
        if total and total != n:
            warns.append(f"{subj}: ghi {n} tiết nhưng tính ra {total}")
        if chosen_all:
            items.append((subj, chosen_all))
    return items, warns


def read_pccm(path: str, periods: dict, old_classes: dict | None = None) -> dict:
    """Đọc sheet phân công. Trả về {"teachers": [...], "issues": [...]}.
    Mỗi GV: name, role, subj1, subj2, gvcn_old, reduce, load, text, items[(môn, [lớp])], subjects, grades."""
    wb = load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        hi = next((i for i, r in enumerate(rows) if any("họ và tên" in _nfc(v).lower() for v in r)
                   and any("phân công" in _nfc(v).lower() for v in r)), None)
        if hi is None:
            continue
        head = [_nfc(v).lower() for v in rows[hi]]

        def col(*keys, start=0):
            for j in range(start, len(head)):
                if any(k in head[j] for k in keys):
                    return j
            return None
        c_name = col("họ và tên")
        c_role = col("kn")
        c_m1 = col("môn đào tạo")
        c_cn = col("cn")
        c_text = col("phân công")
        c_load = col("tiết", start=(c_text or 0) + 1)
        c_tc = col("tc")
        c_hsg = col("bdhsg", "hsg")
        teachers, issues = [], []
        grade_classes = old_classes or {}
        for r in rows[hi + 1:]:
            r = list(r) + [None] * 30
            name = _nfc(r[c_name]) if c_name is not None else ""
            if not name or not re.search(r"[^\W\d_]", name) or len(name.split()) < 2:
                continue
            if "người lập" in name.lower() or "hiệu trưởng" in name.lower():
                break
            s1 = norm_subject(r[c_m1]) if c_m1 is not None else None
            s2 = norm_subject(r[c_m1 + 1]) if c_m1 is not None else None
            text = _nfc(r[c_text]) if c_text is not None else ""
            items, warns = parse_assign_text(text, s1, grade_classes, periods)
            try:
                load = int(r[c_load]) if c_load is not None and r[c_load] not in (None, "") else None
            except (TypeError, ValueError):
                load = None
            tc = r[c_tc] if c_tc is not None else None
            reduce = 0
            if isinstance(tc, (int, float)) and load is not None:
                reduce = int(tc) - load - int(r[c_hsg] or 0 if c_hsg is not None and isinstance(r[c_hsg], (int, float)) else 0)
            subjects, grades = [], {}
            for s, cls in items:
                if s not in subjects:
                    subjects.append(s)
                for c in cls:
                    g = c[0]
                    grades.setdefault(s, [])
                    if g not in grades[s]:
                        grades[s].append(g)
            if s1 and s1 not in subjects and s1 not in ("HĐTN",):
                subjects.insert(0, s1)
            computed = sum(periods.get(s, {}).get(c[0], 0) for s, cls in items for c in cls)
            teachers.append({"name": title_name(name), "role": _nfc(r[c_role]) if c_role is not None else "",
                             "subj1": s1, "subj2": s2, "gvcn_old": _nfc(r[c_cn]) if c_cn is not None else "",
                             "reduce": max(reduce, 0), "load": load if load is not None else computed,
                             "text": text, "items": items, "subjects": subjects, "grades": grades})
            for w in warns:
                issues.append(f"{title_name(name)}: {w} (dòng gốc: \"{text}\")")
        return {"teachers": teachers, "issues": issues, "sheet": ws.title}
    return {"teachers": [], "issues": ["Không tìm thấy bảng phân công (cần có cột 'Họ và tên' và 'Phân công')."]}


# ------------------------------------------------------------------ tạo dự án
SUBJECT_RULES = {  # môn: (kiểu tiết, phòng/sân, học trái buổi mọi khối)
    "Ngữ văn": ("lien_1", "", False),
    "Toán": ("cach", "", False),
    "Thể dục": ("kep", "san", True),
    "HĐTN": ("mot_buoi", "", True),
    "GDĐP": ("khong", "", True),
    "Tin học": ("khong", "tin", False),
}
SUBJECT_ORDER = ["Ngữ văn", "Toán", "Tiếng Anh", "Vật lí", "Hóa học", "Sinh học", "Lịch sử", "Địa lí", "GDCD",
                 "Tin học", "Công nghệ", "Âm nhạc", "Mĩ thuật", "Thể dục", "GDĐP", "HĐTN"]


def build_project(gv: dict, periods: dict, pccm: dict, base: dict | None = None,
                  extra_teachers: list | None = None) -> dict:
    """Tạo dự án từ file chủ nhiệm + bảng số tiết + PCCM kỳ cũ.
    extra_teachers: [{"name", "subjects":[...], "target"}] cho GV mới."""
    from . import model
    p = model.empty_project() if base is None else base
    p["grades"] = []
    for g in sorted(gv["classes"]):
        p["grades"].append({"name": g, "shift": gv["shift"].get(g, "S"), "classes": list(gv["classes"][g])})
    subs = []
    for name in SUBJECT_ORDER + [s for s in periods if s not in SUBJECT_ORDER]:
        if name not in periods:
            continue
        mode, res, trai = SUBJECT_RULES.get(name, ("khong", "", False))
        subs.append({"name": name, "periods": dict(periods[name]), "trai_grades": list("6789") if trai else [],
                     "double": mode, "resource": res})
    p["subjects"] = subs
    auto_tin_trai(p)

    teachers = []
    names = []
    for t in pccm.get("teachers", []):
        old = {}
        for s, cs in t["items"]:
            old.setdefault(s, []).extend(cs)
        teachers.append({"name": t["name"], "gvcn": "", "prefs": {"con_nho": False, "o_xa": False}, "busy": [],
                         "subjects": t["subjects"], "subj1": t["subj1"], "subj2": t["subj2"], "grades": t["grades"],
                         "target": t["load"], "kn": max(int(t["reduce"] or 0) - (4 if t.get("gvcn_old") else 0), 0),
                         "role": t["role"], "old": old})
        names.append(t["name"])
    notes = []
    for c, nm in gv["gvcn"].items():
        hit, sure = match_name(nm, names)
        if hit:
            if not sure:
                notes.append(f"Đã ghép '{nm}' (file chủ nhiệm) với '{hit}' (PCCM).")
            next(t for t in teachers if t["name"] == hit)["gvcn"] = c
        else:
            ex = next((e for e in (extra_teachers or []) if e["name"] == nm), None)
            teachers.append({"name": nm, "gvcn": c, "prefs": {"con_nho": False, "o_xa": False}, "busy": [],
                             "subjects": list(ex["subjects"]) if ex else [], "subj1": (ex["subjects"][0] if ex and ex["subjects"] else None),
                             "subj2": None, "grades": {}, "target": int(ex["target"]) if ex else 0,
                             "kn": 0, "role": "", "old": {}, "new": True})
            names.append(nm)
    p["teachers"] = teachers
    p["assign"] = []
    p["result"] = None
    return {"project": p, "notes": notes}


def auto_tin_trai(p: dict) -> list:
    """Khối nào buổi chính quá tải thì cho Tin học học trái buổi. Trả về các khối đã chuyển."""
    days = int(p["days"])
    P = int(p["max_periods"])
    moved = []
    tin = next((s for s in p["subjects"] if s["name"] == "Tin học"), None)
    for g in p["grades"]:
        nf = sum(1 for f in p["fixed"] if f["shift"] == g["shift"] and f["day"] < 2 + days)
        cap = days * P - nf
        main = sum(int(s["periods"].get(g["name"], 0) or 0) for s in p["subjects"] if g["name"] not in s["trai_grades"])
        if tin and main > cap and g["name"] not in tin["trai_grades"]:
            tin["trai_grades"].append(g["name"])
            moved.append(g["name"])
    return moved
