"""Các bảng chỉnh sửa dùng trong hộp thoại: trường & lớp, môn học, sửa tay phân công."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QStyledItemDelegate,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import model, solver
from .model import DOUBLE_MODES, RESOURCES

APP_NAME = "Xếp TKB Giáo viên"
MISSING_COLOR = "#FDD8D8"
DISABLED_COLOR = "#F3F4F6"


def _ro(text) -> QTableWidgetItem:
    it = QTableWidgetItem(str(text))
    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
    return it


def _chk(on: bool) -> QTableWidgetItem:
    it = QTableWidgetItem()
    it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
    it.setCheckState(Qt.Checked if on else Qt.Unchecked)
    return it


def _txt(table, r, c, default=""):
    it = table.item(r, c)
    return it.text().strip() if it else default


def _int(s, default=0):
    try:
        return int(str(s).strip())
    except (TypeError, ValueError):
        return default


def _btn(text, slot, tip=None):
    b = QPushButton(text)
    b.clicked.connect(slot)
    if tip:
        b.setToolTip(tip)
    return b


def _table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setAlternatingRowColors(True)
    return t


# =================================================================== Tab 1
class SchoolTab(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        g1 = QGroupBox("Thông tin chung")
        f = QFormLayout(g1)
        self.school = QLineEdit()
        self.year = QLineEdit()
        self.days = QSpinBox(); self.days.setRange(5, 6); self.days.setSuffix(" ngày (Thứ 2 → Thứ 6/7)")
        f.addRow("Tên trường:", self.school)
        f.addRow("Năm học:", self.year)
        f.addRow("Số ngày học/tuần:", self.days)
        self.gdays = QLineEdit()
        self.gdays.setPlaceholderText("VD: 2, 6")
        f.addRow("Ngày GVCN phải có tiết dạy lớp mình:", self.gdays)
        top.addWidget(g1, 2)
        g2 = QGroupBox("Quy định buổi học")
        f2 = QFormLayout(g2)
        self.maxp = QSpinBox(); self.maxp.setRange(4, 6)
        self.minm = QSpinBox(); self.minm.setRange(0, 6)
        self.maxt = QSpinBox(); self.maxt.setRange(1, 6)
        self.tin = QSpinBox(); self.tin.setRange(1, 5)
        self.san = QSpinBox(); self.san.setRange(1, 10)
        f2.addRow("Số tiết tối đa mỗi buổi:", self.maxp)
        f2.addRow("Buổi chính học ít nhất (tiết):", self.minm)
        f2.addRow("Trái buổi tối đa (tiết):", self.maxt)
        f2.addRow("Số phòng Tin học:", self.tin)
        f2.addRow("Sân thể dục: tối đa mấy lớp/tiết:", self.san)
        top.addWidget(g2, 2)
        lay.addLayout(top)

        g3 = QGroupBox("Khối và lớp  (tên lớp tự tạo theo số lớp, có thể sửa: cách nhau dấu phẩy)")
        v3 = QVBoxLayout(g3)
        self.grades = _table(["Khối", "Học chính buổi", "Số lớp", "Tên các lớp"])
        self.grades.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.grades.setColumnWidth(1, 130)
        v3.addWidget(self.grades)
        lay.addWidget(g3, 1)

        g5 = QGroupBox("Ngày học đặc biệt (VD: thứ 5 buổi chính chỉ học 2 tiết). Ngày không có ở đây học bình thường.")
        v5 = QVBoxLayout(g5)
        self.rules = _table(["Thứ", "Buổi chính ít nhất (tiết)", "Buổi chính nhiều nhất (tiết)", "Cho học trái buổi"])
        self.rules.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v5.addWidget(self.rules)
        hb5 = QHBoxLayout()
        hb5.addWidget(_btn("+ Thêm ngày đặc biệt", lambda: self._add_rule({"day": 5, "min_main": 2, "max_main": 2, "allow_trai": True})))
        hb5.addWidget(_btn("− Xoá dòng chọn", lambda: self.rules.removeRow(self.rules.currentRow())))
        hb5.addStretch()
        v5.addLayout(hb5)
        lay.addWidget(g5, 1)

        g4 = QGroupBox("Tiết cố định (áp dụng cho các lớp học chính ở buổi đó)")
        v4 = QVBoxLayout(g4)
        self.fixed = _table(["Thứ", "Buổi", "Tiết", "Nội dung", "GV chủ nhiệm dự"])
        self.fixed.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        v4.addWidget(self.fixed)
        hb = QHBoxLayout()
        hb.addWidget(_btn("+ Thêm tiết cố định", lambda: self._add_fixed({"day": 2, "shift": "S", "period": 1, "label": "", "gvcn": True})))
        hb.addWidget(_btn("− Xoá dòng chọn", lambda: self.fixed.removeRow(self.fixed.currentRow())))
        hb.addStretch()
        v4.addLayout(hb)
        lay.addWidget(g4, 1)

    def _add_rule(self, r_):
        r = self.rules.rowCount()
        self.rules.insertRow(r)
        d = QSpinBox(); d.setRange(2, 7); d.setValue(int(r_["day"])); d.setPrefix("Thứ ")
        a = QSpinBox(); a.setRange(0, 6); a.setValue(int(r_["min_main"]))
        b = QSpinBox(); b.setRange(0, 6); b.setValue(int(r_["max_main"]))
        self.rules.setCellWidget(r, 0, d)
        self.rules.setCellWidget(r, 1, a)
        self.rules.setCellWidget(r, 2, b)
        self.rules.setItem(r, 3, _chk(r_.get("allow_trai", True)))

    def _add_fixed(self, f):
        r = self.fixed.rowCount()
        self.fixed.insertRow(r)
        d = QSpinBox(); d.setRange(2, 7); d.setValue(f["day"]); d.setPrefix("Thứ ")
        s = QComboBox(); s.addItems(["Sáng", "Chiều"]); s.setCurrentIndex(0 if f["shift"] == "S" else 1)
        q = QSpinBox(); q.setRange(1, 6); q.setValue(f["period"])
        self.fixed.setCellWidget(r, 0, d)
        self.fixed.setCellWidget(r, 1, s)
        self.fixed.setCellWidget(r, 2, q)
        self.fixed.setItem(r, 3, QTableWidgetItem(f["label"]))
        self.fixed.setItem(r, 4, _chk(f.get("gvcn", True)))

    def load(self, p):
        self.school.setText(p["school"]); self.year.setText(p["year"])
        self.gdays.setText(", ".join(str(d) for d in p.get("gvcn_days", [])))
        self.days.setValue(p["days"]); self.maxp.setValue(p["max_periods"])
        self.minm.setValue(p["min_main_lessons"]); self.maxt.setValue(p["max_trai"])
        self.tin.setValue(p.get("room_tin", 1)); self.san.setValue(p.get("san", 2))
        self.grades.setRowCount(0)
        for g in p["grades"]:
            r = self.grades.rowCount()
            self.grades.insertRow(r)
            self.grades.setItem(r, 0, _ro(f"Khối {g['name']}"))
            sh = QComboBox(); sh.addItems(["Sáng", "Chiều"]); sh.setCurrentIndex(0 if g["shift"] == "S" else 1)
            self.grades.setCellWidget(r, 1, sh)
            n = QSpinBox(); n.setRange(0, 30); n.setValue(len(g["classes"]))
            name = g["name"]
            n.valueChanged.connect(lambda v, row=r, gn=name: self.grades.setItem(
                row, 3, QTableWidgetItem(", ".join(model.gen_class_names(gn, v)))))
            self.grades.setCellWidget(r, 2, n)
            self.grades.setItem(r, 3, QTableWidgetItem(", ".join(g["classes"])))
        self.fixed.setRowCount(0)
        for f in p["fixed"]:
            self._add_fixed(f)
        self.rules.setRowCount(0)
        for r_ in p.get("day_rules", []):
            self._add_rule(r_)

    def store(self, p):
        p["school"] = self.school.text().strip(); p["year"] = self.year.text().strip()
        p["gvcn_days"] = sorted({_int(x) for x in self.gdays.text().replace(";", ",").split(",") if 2 <= _int(x) <= 7})
        p["days"] = self.days.value(); p["max_periods"] = self.maxp.value()
        p["min_main_lessons"] = self.minm.value(); p["max_trai"] = self.maxt.value()
        p["room_tin"] = self.tin.value(); p["san"] = self.san.value()
        for r, g in enumerate(p["grades"]):
            g["shift"] = "S" if self.grades.cellWidget(r, 1).currentIndex() == 0 else "C"
            g["classes"] = [c.strip() for c in _txt(self.grades, r, 3).replace(";", ",").split(",") if c.strip()]
        fx = []
        for r in range(self.fixed.rowCount()):
            lab = _txt(self.fixed, r, 3)
            if not lab:
                continue
            fx.append({"day": self.fixed.cellWidget(r, 0).value(),
                       "shift": "S" if self.fixed.cellWidget(r, 1).currentIndex() == 0 else "C",
                       "period": self.fixed.cellWidget(r, 2).value(), "label": lab,
                       "gvcn": self.fixed.item(r, 4).checkState() == Qt.Checked})
        p["fixed"] = fx
        p["day_rules"] = [{"day": self.rules.cellWidget(r, 0).value(), "min_main": self.rules.cellWidget(r, 1).value(),
                           "max_main": self.rules.cellWidget(r, 2).value(),
                           "allow_trai": self.rules.item(r, 3).checkState() == Qt.Checked}
                          for r in range(self.rules.rowCount())]


# =================================================================== Tab 2
class SubjectTab(QWidget):
    GR = ["6", "7", "8", "9"]

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Số tiết/tuần của từng môn theo khối. Môn học trái buổi: ghi các khối học trái buổi, "
                             "ví dụ '6,7'. Để trống = học buổi chính.\nSố tiết mặc định chỉ để tham khảo, "
                             "nhà trường sửa lại cho đúng kế hoạch giáo dục. Chào cờ và sinh hoạt lớp đã tính ở tiết cố định."))
        self.t = _table(["Tên môn", "Khối 6", "Khối 7", "Khối 8", "Khối 9", "Trái buổi ở khối",
                         "Số tiết trong ngày", "Dùng phòng/sân"])
        h = self.t.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, 5):
            self.t.setColumnWidth(c, 60)
        self.t.setColumnWidth(5, 120)
        self.t.setColumnWidth(6, 260)
        self.t.setColumnWidth(7, 130)
        lay.addWidget(self.t)
        hb = QHBoxLayout()
        hb.addWidget(_btn("+ Thêm môn", lambda: self._add(model._subj("", 1))))
        hb.addWidget(_btn("− Xoá môn chọn", lambda: self.t.removeRow(self.t.currentRow())))
        hb.addWidget(_btn("Khôi phục mặc định", self._reset))
        hb.addStretch()
        lay.addLayout(hb)

    def _reset(self):
        if QMessageBox.question(self, APP_NAME, "Thay toàn bộ môn học bằng danh sách mặc định?") == QMessageBox.Yes:
            self.t.setRowCount(0)
            for s in model.default_subjects():
                self._add(s)

    def _add(self, s):
        r = self.t.rowCount()
        self.t.insertRow(r)
        self.t.setItem(r, 0, QTableWidgetItem(s["name"]))
        for j, g in enumerate(self.GR):
            it = QTableWidgetItem(str(s["periods"].get(g, 0)))
            it.setTextAlignment(Qt.AlignCenter)
            self.t.setItem(r, 1 + j, it)
        self.t.setItem(r, 5, QTableWidgetItem(",".join(s.get("trai_grades", []))))
        dm = QComboBox()
        for k, v in DOUBLE_MODES.items():
            dm.addItem(v, k)
        dm.setCurrentIndex(max(0, dm.findData(s.get("double", "khong"))))
        self.t.setCellWidget(r, 6, dm)
        rs = QComboBox()
        for k, v in RESOURCES.items():
            rs.addItem(v, k)
        rs.setCurrentIndex(max(0, rs.findData(s.get("resource", ""))))
        self.t.setCellWidget(r, 7, rs)

    def load(self, p):
        self.t.setRowCount(0)
        for s in p["subjects"]:
            self._add(s)

    def store(self, p):
        out = []
        for r in range(self.t.rowCount()):
            name = _txt(self.t, r, 0)
            if not name:
                continue
            tg = [g.strip() for g in _txt(self.t, r, 5).replace(";", ",").split(",") if g.strip()]
            out.append({"name": name,
                        "periods": {g: _int(_txt(self.t, r, 1 + j)) for j, g in enumerate(self.GR)},
                        "trai_grades": tg,
                        "double": self.t.cellWidget(r, 6).currentData(),
                        "resource": self.t.cellWidget(r, 7).currentData()})
        p["subjects"] = out


# =================================================================== Tab 4
class TeacherDelegate(QStyledItemDelegate):
    def __init__(self, tab):
        super().__init__(tab)
        self.tab = tab

    def createEditor(self, parent, option, index):
        cb = QComboBox(parent)
        cb.addItems([""] + self.tab.teacher_names)
        return cb

    def setEditorData(self, ed, index):
        ed.setCurrentText(index.data() or "")
        ed.showPopup()

    def setModelData(self, ed, mdl, index):
        mdl.setData(index, ed.currentText())


class AssignTab(QWidget):
    def __init__(self):
        super().__init__()
        self.teacher_names = []
        self.subjects = []
        self.classes = []
        self.loading = False
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Bảng phân công: hàng = lớp, cột = môn. Nháy đúp vào ô để chọn giáo viên. "
                             "Có thể chọn nhiều ô rồi gán nhanh. Ô đỏ = chưa có giáo viên, ô xám = khối không học môn này."))
        hb = QHBoxLayout()
        hb.addWidget(QLabel("Gán nhanh cho các ô đang chọn:"))
        self.quick = QComboBox()
        self.quick.setMinimumWidth(220)
        hb.addWidget(self.quick)
        hb.addWidget(_btn("Gán", self._quick_assign))
        hb.addWidget(_btn("Xoá giáo viên ở ô chọn", lambda: self._quick_assign(clear=True)))
        hb.addStretch()
        self.summary = QLabel()
        hb.addWidget(self.summary)
        lay.addLayout(hb)
        self.t = QTableWidget()
        self.t.setItemDelegate(TeacherDelegate(self))
        self.t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.t.itemChanged.connect(self._changed)
        lay.addWidget(self.t)

    def _quick_assign(self, clear=False):
        name = "" if clear else self.quick.currentText()
        for it in self.t.selectedItems():
            if it.flags() & Qt.ItemIsEditable:
                it.setText(name)

    def _changed(self, it):
        if self.loading:
            return
        self._paint(it)
        self._summary()

    def _paint(self, it):
        if not (it.flags() & Qt.ItemIsEditable):
            return
        it.setBackground(QBrush(QColor(MISSING_COLOR)) if not it.text() else QBrush())

    def _summary(self):
        miss = sum(1 for r in range(self.t.rowCount()) for c in range(self.t.columnCount())
                   if self.t.item(r, c) and (self.t.item(r, c).flags() & Qt.ItemIsEditable) and not self.t.item(r, c).text())
        self.summary.setText(f"Còn thiếu: {miss} ô" if miss else "Đã phân công đủ ✓")

    def load(self, p):
        self.loading = True
        ctx = solver.Ctx(p)
        self.teacher_names = [t["name"] for t in p["teachers"]]
        self.quick.clear(); self.quick.addItems(self.teacher_names)
        self.subjects = [s["name"] for s in p["subjects"]]
        self.classes = [c for c, _, _ in ctx.classes]
        self.t.clear()
        self.t.setRowCount(len(self.classes))
        self.t.setColumnCount(len(self.subjects))
        self.t.setHorizontalHeaderLabels(self.subjects)
        self.t.setVerticalHeaderLabels(self.classes)
        for i, c in enumerate(self.classes):
            for j, s in enumerate(self.subjects):
                it = QTableWidgetItem(ctx.owner.get((c, s), ""))
                if ctx.n_periods(c, s) == 0:
                    it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                    it.setBackground(QBrush(QColor(DISABLED_COLOR)))
                    it.setText("")
                self.t.setItem(i, j, it)
                self._paint(it)
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.t.horizontalHeader().setMinimumSectionSize(110)
        self.loading = False
        self._summary()

    def store(self, p):
        if not self.classes:
            return
        groups = {}
        for i, c in enumerate(self.classes):
            for j, s in enumerate(self.subjects):
                it = self.t.item(i, j)
                if it and it.text().strip():
                    groups.setdefault((it.text().strip(), s), []).append(c)
        # giữ phân công của lớp/môn không có trên bảng (VD: môn 0 tiết)
        keep = [a for a in p["assign"] if a["subject"] not in self.subjects]
        new = keep + [{"teacher": t, "subject": s, "classes": cs} for (t, s), cs in groups.items()]

        def norm(lst):
            return sorted((a["teacher"], a["subject"], c) for a in lst for c in a["classes"])
        if norm(new) != norm(p["assign"]):
            p["assign"] = new
