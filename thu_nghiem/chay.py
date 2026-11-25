import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tkb import model, solver, excel
D = os.path.dirname(os.path.abspath(__file__))
p = model.load(os.path.join(D, "thu_nghiem.tkb"))
p["time_limit"] = 120
e, w = solver.check(p)
print("LỖI:", e); print("LƯU Ý:", w)
if e: sys.exit()
last = [""]
r = solver.solve(p, log=lambda s: last.__setitem__(0, s))
print(last[0]); print("Trạng thái:", r["status"], r["seconds"], "giây")
p["result"] = r
model.save(p, os.path.join(D, "thu_nghiem.tkb"))
excel.export(p, r["lessons"], os.path.join(D, "TKB_thu_nghiem.xlsx"))
ev = solver.evaluate(p, r["lessons"])
print("Nguyện vọng chưa đạt:", collections.Counter(model.PREF_LABELS[k] for _, k, _ in ev["issues"]))
for t, k, d in ev["issues"]: print("  -", t, "|", model.PREF_LABELS[k], "|", d)
print("Cảnh báo lớp:", ev["class_warn"])
for t, st in ev["stats"].items(): print(f"  {t:26s} {st['periods']:3d} tiết  {st['sessions']:2d} buổi  {st['both_days']} ngày 2 buổi")
