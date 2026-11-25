"""Tạo dữ liệu thử nghiệm: 19 lớp, 26 GV, ghi ra file Excel mẫu rồi nhập lại như người dùng."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tkb import model, excel

D = os.path.dirname(os.path.abspath(__file__))
p = model.empty_project()
p["school"] = "TRƯỜNG THCS THỬ NGHIỆM"
n = {"6": 5, "7": 5, "8": 5, "9": 4}
for g in p["grades"]:
    g["classes"] = model.gen_class_names(g["name"], n[g["name"]])
C = {g["name"]: g["classes"] for g in p["grades"]}
ALL = sum(C.values(), [])

rows = []  # (tên, môn, lớp)
def a(t, s, cls): rows.append((t, s, cls))
a("Nguyễn Thị Thanh Hương", "Toán", C["6"])
a("Trần Văn Bình", "Toán", C["7"])
a("Lê Thị Kim Oanh", "Toán", C["8"])
a("Phạm Quốc Việt", "Toán", C["9"])
a("Hoàng Thị Ngọc Lan", "Ngữ văn", C["6"])
a("Đỗ Thị Hồng Nhung", "Ngữ văn", C["7"])
a("Vũ Thị Thu Trang", "Ngữ văn", C["8"])
a("Ngô Văn Hải", "Ngữ văn", C["9"])
a("Bùi Thị Mỹ Linh", "Tiếng Anh", C["6"] + C["7"][:1])
a("Đặng Thị Phương", "Tiếng Anh", C["7"][1:] + C["8"][:2])
a("Lý Văn Toàn", "Tiếng Anh", C["8"][2:] + C["9"])
a("Huỳnh Thị Bích", "KHTN", C["6"])
a("Phan Văn Lộc", "KHTN", C["7"])
a("Trương Thị Hạnh", "KHTN", C["8"])
a("Mai Văn Đức", "KHTN", C["9"])
a("Dương Thị Hoa", "Lịch sử", C["6"] + C["7"])
a("Lâm Văn Tùng", "Lịch sử", C["8"] + C["9"])
a("Châu Thị Diễm", "Địa lí", ALL)
a("Tạ Thị Thu", "GDCD", ALL)
a("Võ Văn Thành", "Công nghệ", ALL)
a("Kiều Thị Ánh", "Âm nhạc", ALL)
a("Hồ Văn Nghĩa", "Mĩ thuật", ALL)
a("Lưu Thị Tuyết", "Tin học", ALL)
a("Quách Văn Mạnh", "Thể dục", C["6"] + C["7"])
a("Đinh Văn Khải", "Thể dục", C["8"] + C["9"])
a("Lâm Văn Tùng", "GDĐP", C["8"] + C["9"])
a("Dương Thị Hoa", "GDĐP", C["6"] + C["7"][:2])
a("Châu Thị Diễm", "GDĐP", C["7"][2:])

names = []
for t, _, _ in rows:
    if t not in names:
        names.append(t)
# Chủ nhiệm: GV Toán/Văn/Anh/KHTN dạy lớp đó
gvcn = {}
for c in ALL:
    for t, s, cls in rows:
        if c in cls and s in ("Ngữ văn", "Toán", "KHTN", "Tiếng Anh") and t not in gvcn.values():
            gvcn[c] = t
            break
for c in ALL:
    if c not in gvcn:
        for t in names:
            if t not in gvcn.values():
                gvcn[c] = t
                break
for c, t in gvcn.items():
    rows.append((t, "HĐTN", [c]))

special = {
    "Hoàng Thị Ngọc Lan": {"con_nho": True},
    "Bùi Thị Mỹ Linh": {"con_nho": True, "no_t1_s": True},
    "Tạ Thị Thu": {"con_nho": True},
    "Phạm Quốc Việt": {"o_xa": True},
    "Lý Văn Toàn": {"o_xa": True, "no_t1_s": True},
    "Đinh Văn Khải": {"o_xa": True},
    "Châu Thị Diễm": {"o_xa": True},
    "Ngô Văn Hải": {"no_t1_c": True},
    "Trần Văn Bình": {"no_t1_s": True, "no_t1_c": True},
}
busy = {"Võ Văn Thành": ["4S"], "Kiều Thị Ánh": ["6C"], "Trương Thị Hạnh": ["3C"]}
teachers = []
for t in names:
    prefs = {"con_nho": False, "o_xa": False, "s5c1": True, "no_t1_s": False, "no_t1_c": False,
             "load34": False, "no_gap": True}
    prefs.update(special.get(t, {}))
    gv = next((c for c, x in gvcn.items() if x == t), "")
    teachers.append({"name": t, "gvcn": gv, "prefs": prefs, "busy": busy.get(t, [])})
p["teachers"] = teachers
p["assign"] = [{"teacher": t, "subject": s, "classes": list(cls)} for t, s, cls in rows]

# Ghi file Excel giáo viên + phân công, rồi nhập lại như người dùng
xl = os.path.join(D, "GiaoVien_PhanCong_thu_nghiem.xlsx")
excel.export_template(p, xl)
ts, asg = excel.import_template(xl)
q = model.empty_project()
q["school"], q["grades"] = p["school"], p["grades"]
q["teachers"], q["assign"] = ts, asg
model.save(q, os.path.join(D, "thu_nghiem.tkb"))
print(len(ts), "giáo viên,", len(asg), "dòng phân công,", len(ALL), "lớp")
