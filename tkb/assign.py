"""Tự động chia phân công chuyên môn (PCCM) cho kỳ mới, dựa vào PCCM kỳ cũ làm điểm tựa."""
from __future__ import annotations

from ortools.sat.python import cp_model

from .importers import MAIN_SUBJECTS
from .model import all_classes, other_shift

ASSIGN_OPTIONS = [
    ("gvcn_own", "GVCN dạy lớp mình, đủ để có tiết vào các ngày quy định (thứ 2, thứ 6)", True),
    ("gvcn_main", "GVCN phải dạy môn chính ở lớp mình (Văn, Toán, Anh, Lí, Hóa, Sinh, Sử, Địa)", False),
    ("keep_load", "Giữ số tiết mỗi giáo viên gần như kỳ trước", True),
    ("keep_grade", "Ưu tiên giáo viên dạy khối mình thường dạy", True),
    ("keep_class", "Ưu tiên giữ lớp cũ khi có thể (ít xáo trộn)", True),
    ("one_shift", "Ưu tiên mỗi giáo viên dạy cùng một ca (đỡ phải dạy cả sáng lẫn chiều)", True),
    ("norm", "Không vượt định mức 19 tiết (đã trừ tiết giảm chủ nhiệm, kiêm nhiệm)", True),
    ("subj2", "Cho giáo viên dạy môn đào tạo thứ 2 khi thiếu người", False),
    ("hdtn_gvcn", "HĐTN giao cho GVCN của lớp", False),
]
DEFAULT_ASSIGN_OPTS = {k: v for k, _, v in ASSIGN_OPTIONS}


def _days_cap(mode: str, n: int) -> int:
    """Số ngày khác nhau tối đa mà n tiết của môn có thể rải ra."""
    if mode == "mot_buoi":
        return 1
    if mode == "kep":
        return n // 2
    if mode == "lien_1":
        return max(n - 1, 1)
    return n


def auto_assign(p: dict, opts: dict | None = None, time_limit: float = 30, log=None) -> dict:
    """Chia lại phân công. Dùng t['subjects'], t['target'], t['grades'], t['old'] của mỗi GV.
    Trả về {"assign": [...], "changes": [...], "issues": [...], "ok": bool}."""
    o = dict(DEFAULT_ASSIGN_OPTS)
    o.update(opts or {})
    classes = all_classes(p)
    cls_g = {c: g for c, g, _ in classes}
    cls_sh = {c: s for c, _, s in classes}
    subj = {s["name"]: s for s in p["subjects"]}
    teachers = [t for t in p["teachers"] if t.get("subjects") or t.get("subj1")]
    gvcn_of = {t["gvcn"]: t["name"] for t in p["teachers"] if t.get("gvcn")}
    gdays = len([d for d in p.get("gvcn_days", []) if 2 <= d < 2 + int(p["days"])])
    issues = []

    def n_per(c, s):
        return int(subj[s]["periods"].get(cls_g[c], 0) or 0)

    def shift_of(c, s):
        return other_shift(cls_sh[c]) if cls_g[c] in subj[s].get("trai_grades", []) else cls_sh[c]

    def can(t, s):
        ss = list(t.get("subjects") or [])
        if o["subj2"] and t.get("subj2"):
            ss.append(t["subj2"])
        if t.get("subj1"):
            ss.append(t["subj1"])
        return s in ss

    m = cp_model.CpModel()
    a = {}
    obj = []
    by_t = {t["name"]: [] for t in teachers}
    for c, g, _ in classes:
        for s in subj:
            n = n_per(c, s)
            if n <= 0:
                continue
            if s == "HĐTN" and o["hdtn_gvcn"] and gvcn_of.get(c) in by_t:
                el = [gvcn_of[c]]
            else:
                el = [t["name"] for t in teachers if can(t, s)]
                if s == "HĐTN" and gvcn_of.get(c) in by_t and gvcn_of[c] not in el:
                    el.append(gvcn_of[c])      # GVCN luôn dạy được HĐTN lớp mình
            if not el:
                issues.append(f"Không có giáo viên nào dạy được {s} (lớp {c}).")
                continue
            vs = []
            for tn in el:
                v = m.NewBoolVar("")
                a[(c, s, tn)] = v
                by_t[tn].append((c, s, n, v))
                vs.append(v)
            m.AddExactlyOne(vs)

    tmap = {t["name"]: t for t in teachers}
    for tn, lst in by_t.items():
        t = tmap[tn]
        load = sum(n * v for _, _, n, v in lst)
        target = int(t.get("target") or 0)
        if lst:
            # số tiết gần kỳ trước
            dev = m.NewIntVar(0, 200, "")
            m.Add(dev >= load - target)
            m.Add(dev >= target - load)
            obj.append((60 if o["keep_load"] else 6, dev))
            if o["norm"]:
                cap = max(19 - int(t.get("kn") or 0) - (4 if t.get("gvcn") else 0), target)
                over = m.NewIntVar(0, 200, "")
                m.Add(over >= load - cap)
                obj.append((80, over))
        # khối thường dạy, lớp cũ, ít khối
        grades = t.get("grades") or {}
        old = {(c, s) for s, cs in (t.get("old") or {}).items() for c in cs}
        used_g = {}
        sh_used = {}
        for c, s, n, v in lst:
            g = cls_g[c]
            if o["keep_grade"] and grades.get(s) and g not in grades[s]:
                obj.append((15 * n, v))
            if o["keep_class"] and (c, s) in old:
                obj.append((-12 * n, v))
            key = (s, g)
            if key not in used_g:
                used_g[key] = m.NewBoolVar("")
                obj.append((4, used_g[key]))
            m.Add(used_g[key] >= v)
            sh = shift_of(c, s)
            if sh == cls_sh[c]:            # chỉ tính buổi chính
                if sh not in sh_used:
                    sh_used[sh] = m.NewBoolVar("")
                m.Add(sh_used[sh] >= v)
        if o["one_shift"] and len(sh_used) == 2:
            both = m.NewBoolVar("")
            m.Add(both >= sh_used["S"] + sh_used["C"] - 1)
            obj.append((100 if (t.get("prefs") or {}).get("o_xa") else 25, both))

    # GVCN dạy lớp mình
    if o["gvcn_own"] and gdays:
        for c, tn in gvcn_of.items():
            if tn not in by_t or c not in cls_g:
                continue
            terms = []
            for (cc, s, t2), v in a.items():
                if cc == c and t2 == tn and (not o["gvcn_main"] or s in MAIN_SUBJECTS):
                    terms.append(_days_cap(subj[s].get("double", "khong"), n_per(c, s)) * v)
            miss = m.NewIntVar(0, gdays, "")
            m.Add(sum(terms) + miss >= gdays)
            obj.append((1000, miss))

    m.Minimize(sum(w * e for w, e in obj))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit)
    solver.parameters.num_search_workers = 8
    st = solver.Solve(m)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"ok": False, "assign": [], "changes": [], "issues": issues + ["Không chia được phân công."]}

    groups = {}
    for (c, s, tn), v in a.items():
        if solver.Value(v):
            groups.setdefault((tn, s), []).append(c)
    order = {c: i for i, (c, _, _) in enumerate(classes)}
    assign = [{"teacher": tn, "subject": s, "classes": sorted(cs, key=order.get)} for (tn, s), cs in groups.items()]

    # thay đổi so với kỳ trước
    new_owner = {(c, s): tn for (tn, s), cs in groups.items() for c in cs}
    old_owner = {}
    for t in p["teachers"]:
        for s, cs in (t.get("old") or {}).items():
            for c in cs:
                old_owner.setdefault((c, s), t["name"])
    changes = []
    for (c, s), tn in sorted(new_owner.items(), key=lambda kv: (kv[0][1], order.get(kv[0][0], 0))):
        ot = old_owner.get((c, s))
        if ot and ot != tn:
            changes.append(f"{s} {c}: {ot} → {tn}")
        elif not ot:
            changes.append(f"{s} {c}: (mới) → {tn}")
    # báo cáo
    loads = {}
    for (tn, s), cs in groups.items():
        loads[tn] = loads.get(tn, 0) + sum(n_per(c, s) for c in cs)
    for t in teachers:
        nl, tg = loads.get(t["name"], 0), int(t.get("target") or 0)
        if tg and abs(nl - tg) >= 2:
            issues.append(f"{t['name']}: {nl} tiết (kỳ trước {tg}).")
    if o["gvcn_own"] and gdays:
        for c, tn in gvcn_of.items():
            if c not in cls_g:
                continue
            if tn not in by_t:
                issues.append(f"{tn} (chủ nhiệm {c}) chưa có thông tin môn dạy nên chưa được phân công.")
                continue
            dcap = sum(_days_cap(subj[s].get("double", "khong"), n_per(c, s))
                       for (tt, s), cs in groups.items() if tt == tn and c in cs
                       and (not o["gvcn_main"] or s in MAIN_SUBJECTS))
            if dcap < gdays:
                issues.append(f"{tn} chủ nhiệm {c} nhưng chỉ dạy lớp này {dcap} buổi/tuần.")
    return {"ok": True, "assign": assign, "changes": changes, "issues": issues, "loads": loads}
