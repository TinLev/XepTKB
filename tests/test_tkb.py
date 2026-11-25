"""Kiểm thử tự động. Chạy: .venv/bin/python -m unittest discover -s tests -v"""
import collections
import copy
import os
import time
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tkb import excel, importers, model, solver  # noqa: E402

GC = {"6": [f"6/{i}" for i in range(6, 12)], "7": [f"7/{i}" for i in range(5, 11)],
      "8": [f"8/{i}" for i in range(5, 11)], "9": [f"9/{i}" for i in range(6, 13)]}
PER = {"Ngữ văn": dict.fromkeys("6789", 4), "Toán": dict.fromkeys("6789", 4), "GDCD": dict.fromkeys("6789", 1),
       "HĐTN": dict.fromkeys("6789", 3), "Tiếng Anh": dict.fromkeys("6789", 3),
       "Lịch sử": {"6": 2, "7": 1, "8": 1, "9": 2}}


def parse(text, default=None):
    return importers.parse_assign_text(text, default, GC, PER)


class DocPCCM(unittest.TestCase):
    """Phần dễ sai nhất khi trường đổi cách ghi: đọc dòng phân công trong PCCM."""

    def test_nhieu_mon_nhieu_khoi(self):
        items, warns = parse("Văn 9-10,11(8)_6- 10(4)_CD9-6,7(2)")
        self.assertEqual(items, [("Ngữ văn", ["9/10", "9/11"]), ("Ngữ văn", ["6/10"]), ("GDCD", ["9/6", "9/7"])])
        self.assertEqual(warns, [])

    def test_ca_khoi(self):
        items, warns = parse("Sử 7(6)")
        self.assertEqual(items, [("Lịch sử", GC["7"])])
        self.assertEqual(warns, [])

    def test_nhieu_khoi_trong_mot_ngoac(self):
        self.assertEqual(parse("HĐTN 6-11;9-10(6)"), ([("HĐTN", ["6/11", "9/10"])], []))

    def test_khong_ghi_mon_thi_lay_mon_dao_tao(self):
        self.assertEqual(parse("9-6,7(8)", "Toán"), ([("Toán", ["9/6", "9/7"])], []))

    def test_khoi_6_lop_6_7(self):
        # 'Văn-6,7(8)': số tiết (8 = 2 lớp × 4) cho biết đây là lớp 6/6 và 6/7
        self.assertEqual(parse("Văn-6,7(8)"), ([("Ngữ văn", ["6/6", "6/7"])], []))

    def test_canh_bao(self):
        self.assertEqual(parse("Xyz 9-6(4)")[0], [])
        self.assertTrue(any("không hiểu tên môn" in w for w in parse("Xyz 9-6(4)")[1]))
        self.assertTrue(any("9/99 không có" in w for w in parse("Toán 9-99(4)")[1]))
        self.assertTrue(any("ghi 10 tiết nhưng tính ra 12" in w for w in parse("Sử 6(10)")[1]))

    def test_ten_mon_viet_tat(self):
        for w, want in [("Văn", "Ngữ văn"), ("hóa9", "Hóa học"), ("CD", "GDCD"), ("TD", "Thể dục"), ("Anh", "Tiếng Anh"),
                        ("an", "Âm nhạc"), ("Lý", "Vật lí"), ("abc", None), ("", None)]:
            self.assertEqual(importers.norm_subject(w), want, w)

    def test_ghep_ten(self):
        names = ["Dương Thị Như Chúc", "Nguyễn Thị Ánh", "Trần Vinh"]
        self.assertEqual(importers.match_name("NGUYỄN THỊ ÁNH", names), ("Nguyễn Thị Ánh", True))
        self.assertEqual(importers.match_name("nguyen thi anh", names), ("Nguyễn Thị Ánh", True))
        self.assertEqual(importers.match_name("Dương Vũ Như Chúc", names), ("Dương Thị Như Chúc", False))
        self.assertEqual(importers.match_name("Lê Văn Vinh", names), (None, False))
        self.assertEqual(importers.match_name("Nguyễn Thị Anh Thư", names), (None, False))


class LuuFile(unittest.TestCase):
    def test_luu_va_mo_lai(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.tkb")
            p = model.sample_project()
            model.save(p, f)
            self.assertEqual(model.load(f)["teachers"], model.normalize(copy.deepcopy(p))["teachers"])
            self.assertEqual(os.listdir(d), ["a.tkb"])          # không để lại file tạm

    def test_loi_khi_ghi_khong_lam_hong_file_cu(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.tkb")
            model.save(model.sample_project(), f)
            before = pathlib.Path(f).read_text(encoding="utf-8")
            with self.assertRaises(TypeError):
                model.save({"x": object()}, f)                  # ghi dở giữa chừng
            self.assertEqual(pathlib.Path(f).read_text(encoding="utf-8"), before)
            self.assertEqual(os.listdir(d), ["a.tkb"])


class SaoLuu(unittest.TestCase):
    def test_sao_luu_gioi_han_va_liet_ke(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from unittest import mock
        from tkb import gui
        with tempfile.TemporaryDirectory() as d:
            docs = pathlib.Path(d)
            src = docs / "tu_dong_luu.tkb"
            model.save(model.sample_project(), str(src))
            stamps = iter(f"2026-11-25_10-{i // 60:02d}-{i % 60:02d}" for i in range(1000))
            with mock.patch.object(gui, "DOCS", docs), mock.patch.object(gui, "KEEP_BACKUPS", 5), \
                    mock.patch.object(gui.time, "strftime", side_effect=lambda fmt, *a: next(stamps) if "%Y-%m-%d_" in fmt else "x"):
                made = [gui.backup_file(src, tag) for tag in ("dang_lam", "truoc_xep", "dinh_ky", "hong", "ban_goc", "truoc_chia", "khan_cap")]
                self.assertTrue(all(made))
                left = sorted(f.name for f in gui.backup_dir().glob("*.tkb"))
                self.assertEqual(len(left), 5)                               # chỉ giữ 5 bản mới nhất
                self.assertTrue(left[-1].endswith("_khan_cap_tu_dong_luu.tkb"))
                self.assertIsNone(gui.backup_file(docs / "khong_co.tkb"))
            with mock.patch.object(gui, "DOCS", docs):
                labels = [lab for _, lab in gui.list_backups()]
                self.assertEqual(len(labels), 4)                             # bản 'hong' không được mời khôi phục
                self.assertIn("lúc phần mềm gặp lỗi", labels[0])             # mới nhất đứng đầu
                self.assertEqual(model.load(str(gui.list_backups()[0][0]))["school"], "TRƯỜNG THCS MẪU")


class XepLich(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = model.sample_project()
        cls.p["time_limit"] = 180              # trần, phòng máy CI 2 nhân chậm
        info = {}
        # Dừng ngay sau phương án tối ưu hoá ~12s (đủ dàn đều tiết) để test không chạy quá lâu
        t0 = time.time()
        cls.r = solver.solve(cls.p, info=info, stop=lambda: info.get("n", 0) >= 2 and time.time() - t0 > 12)
        cls.lessons = cls.r["lessons"]
        if not cls.lessons:
            raise AssertionError(f"Không xếp được dữ liệu mẫu trong {cls.p['time_limit']}s (status={cls.r['status']})")

    def test_du_lieu_mau_hop_le(self):
        self.assertEqual(solver.check(self.p)[0], [])

    def test_du_tiet_khong_trung(self):
        self.assertTrue(self.lessons)
        ctx = solver.Ctx(self.p)
        self.assertEqual(len(self.lessons), sum(n for _, _, _, n, _ in ctx.groups()))
        for who in ("class", "teacher"):
            slots = collections.Counter((L[who], L["day"], L["shift"], L["period"]) for L in self.lessons)
            self.assertEqual([k for k, n in slots.items() if n > 1], [], f"trùng tiết theo {who}")
        self.assertEqual(solver.evaluate(self.p, self.lessons)["class_warn"], [])

    def test_khong_don_tiet_vao_mot_ngay(self):
        # không ai phải dạy quá mức vừa phải + 1 tiết trong một ngày
        for t in self.p["teachers"]:
            per = collections.Counter(L["day"] for L in self.lessons if L["teacher"] == t["name"])
            cap = model.day_cap(sum(per.values()), 5)
            self.assertLessEqual(max(per.values(), default=0), cap + 1, t["name"])

    def test_muc_vua_phai_moi_ngay(self):
        self.assertEqual([model.day_cap(n, 5) for n in (3, 14, 18, 19, 21, 28)], [4, 4, 5, 5, 6, 7])

    def test_toi_uu_lai_giu_tiet_ghim(self):
        cur = copy.deepcopy(self.lessons)
        moved = 0
        for i, L in enumerate(cur):                              # chuyển tay 2 tiết sang chỗ khác hợp lệ rồi ghim
            if moved == 2:
                break
            for d in model.days_list(self.p):
                for q in range(1, 6):
                    if (d, q) != (L["day"], L["period"]) and solver.check_move(self.p, cur, i, d, L["shift"], q) == "":
                        L["day"], L["period"], L["pin"] = d, q, True
                        moved += 1
                        break
                if L.get("pin"):
                    break
        pins = {solver._lkey(L) for L in cur if L.get("pin")}
        self.assertEqual(len(pins), 2)
        q = copy.deepcopy(self.p)
        q["time_limit"] = 120
        info = {}
        r = solver.solve(q, keep=cur, info=info,
                         stop=lambda: 0 < info.get("best", 10 ** 9) < solver.PIN_WEIGHT)
        self.assertEqual({solver._lkey(L) for L in r["lessons"] if L.get("pin")}, pins)
        self.assertEqual(r["lost_pins"], [])
        self.assertEqual(len(r["lessons"]), len(cur))

    def test_xuat_excel(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "tkb.xlsx")
            excel.export(self.p, self.lessons, f)
            self.assertGreater(os.path.getsize(f), 5000)


if __name__ == "__main__":
    unittest.main()
