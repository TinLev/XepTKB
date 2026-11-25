"""Giao diện chính (PySide6)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import traceback

from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
                               QSpinBox, QSplitter, QStyledItemDelegate, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from . import excel, model, solver
from .model import (DOUBLE_MODES, PREF_LABELS, RESOURCES, SHIFT_NAMES, TEACHER_PREF_HEADERS,
                    TEACHER_PREF_KEYS)

APP_NAME = "Xếp TKB Giáo viên"
SUBJECT_COLORS = ["#FDE2E4", "#E2ECE9", "#DDEBF7", "#FFF1C1", "#E8DFF5", "#FCE1C9", "#D5F0E3",
                  "#F1E3D3", "#E0F2F1", "#F8E1F4", "#E3F2C1", "#D9E7FF", "#FFE5B4", "#E6E6FA"]
FIXED_COLOR = "#E5E7EB"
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


def input_hash(p: dict) -> str:
    q = {k: v for k, v in p.items() if k not in ("result", "time_limit")}
    return hashlib.md5(json.dumps(q, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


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


# =================================================================== Tab 3
class TeacherTab(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Mỗi dòng 1 giáo viên. Tick vào nguyện vọng của từng người. "
                             "Lịch bận: Thứ + S (sáng) / C (chiều), ví dụ '2S, 4C' = bận sáng thứ 2 và chiều thứ 4."))
        heads = ["Họ tên", "Chủ nhiệm lớp"] + [TEACHER_PREF_HEADERS[k] for k in TEACHER_PREF_KEYS] + ["Lịch bận", "Số tiết\n/tuần"]
        self.t = _table(heads)
        self.t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.t.horizontalHeader().setMinimumHeight(62)
        self.t.setColumnWidth(1, 90)
        for j in range(len(TEACHER_PREF_KEYS)):
            self.t.setColumnWidth(2 + j, 105)
        lay.addWidget(self.t)
        hb = QHBoxLayout()
        hb.addWidget(_btn("+ Thêm giáo viên", lambda: self._add({"name": "", "gvcn": "", "prefs": dict(model.DEFAULT_TEACHER_PREFS), "busy": []}, [], 0)))
        hb.addWidget(_btn("− Xoá giáo viên chọn", self._del))
        hb.addWidget(_btn("Tick cả cột đang chọn", lambda: self._fill_col(True)))
        hb.addWidget(_btn("Bỏ tick cả cột", lambda: self._fill_col(False)))
        hb.addStretch()
        hb.addWidget(_btn("Xuất file Excel mẫu…", win.export_template))
        hb.addWidget(_btn("Nhập từ Excel…", win.import_template))
        lay.addLayout(hb)

    def _del(self):
        rows = sorted({i.row() for i in self.t.selectedIndexes()}, reverse=True)
        for r in rows:
            self.t.removeRow(r)

    def _fill_col(self, on):
        c = self.t.currentColumn()
        if not (2 <= c < 2 + len(TEACHER_PREF_KEYS)):
            QMessageBox.information(self, APP_NAME, "Hãy bấm chọn một ô trong cột nguyện vọng trước.")
            return
        for r in range(self.t.rowCount()):
            self.t.item(r, c).setCheckState(Qt.Checked if on else Qt.Unchecked)

    def _add(self, t, classes, load):
        r = self.t.rowCount()
        self.t.insertRow(r)
        self.t.setItem(r, 0, QTableWidgetItem(t["name"]))
        cb = QComboBox()
        cb.addItems([""] + classes)
        if t.get("gvcn") and cb.findText(t["gvcn"]) < 0:
            cb.addItem(t["gvcn"])
        cb.setCurrentText(t.get("gvcn", ""))
        self.t.setCellWidget(r, 1, cb)
        for j, k in enumerate(TEACHER_PREF_KEYS):
            self.t.setItem(r, 2 + j, _chk(t["prefs"].get(k, False)))
        n = 2 + len(TEACHER_PREF_KEYS)
        self.t.setItem(r, n, QTableWidgetItem(", ".join(t.get("busy", []))))
        it = _ro(load or "")
        it.setTextAlignment(Qt.AlignCenter)
        self.t.setItem(r, n + 1, it)

    def load(self, p):
        classes = [c for c, _, _ in model.all_classes(p)]
        ctx = solver.Ctx(p)
        load = {}
        for c, s, t, n, sh in ctx.groups():
            if t:
                load[t] = load.get(t, 0) + n
        self.t.setRowCount(0)
        for t in p["teachers"]:
            self._add(t, classes, load.get(t["name"], 0))

    def store(self, p):
        old = {t["name"]: t for t in p["teachers"]}
        out = []
        n = 2 + len(TEACHER_PREF_KEYS)
        for r in range(self.t.rowCount()):
            name = _txt(self.t, r, 0)
            if not name:
                continue
            prefs = {k: self.t.item(r, 2 + j).checkState() == Qt.Checked for j, k in enumerate(TEACHER_PREF_KEYS)}
            out.append({"name": name, "gvcn": self.t.cellWidget(r, 1).currentText().strip(),
                        "prefs": prefs, "busy": model.parse_busy(_txt(self.t, r, n))})
        # đổi tên GV -> cập nhật phân công theo vị trí dòng
        olds = [t["name"] for t in p["teachers"]]
        if len(olds) == len(out):
            ren = {a: b["name"] for a, b in zip(olds, out) if a != b["name"]}
            for a in p["assign"]:
                a["teacher"] = ren.get(a["teacher"], a["teacher"])
        p["teachers"] = out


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


# =================================================================== Tab 5
class SolveWorker(QObject):
    log = Signal(str)
    done = Signal(object)

    def __init__(self, p):
        super().__init__()
        self.p = p
        self.stopped = False

    def run(self):
        try:
            r = solver.solve(self.p, log=self.log.emit, stop=lambda: self.stopped)
        except Exception:
            r = {"status": "error", "error": traceback.format_exc(), "lessons": []}
        self.done.emit(r)


class SolveTab(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        g = QGroupBox("Thứ tự ưu tiên nguyện vọng (trên cùng = quan trọng nhất)")
        v = QVBoxLayout(g)
        self.prio = QListWidget()
        v.addWidget(self.prio)
        hb = QHBoxLayout()
        hb.addWidget(_btn("▲ Lên", lambda: self._move(-1)))
        hb.addWidget(_btn("▼ Xuống", lambda: self._move(1)))
        v.addLayout(hb)
        v.addWidget(QLabel("Điều kiện bắt buộc (không trùng tiết, đủ số tiết, phòng Tin, sân, "
                           "quy định Văn/Toán, lịch bận) luôn được đảm bảo trước."))
        left.addWidget(g)
        g2 = QGroupBox("Xếp lịch")
        f = QFormLayout(g2)
        self.limit = QSpinBox(); self.limit.setRange(10, 3600); self.limit.setSuffix(" giây")
        self.limit.setToolTip("Chạy càng lâu, lịch càng tốt. 1–3 phút thường là đủ.")
        f.addRow("Thời gian chạy tối đa:", self.limit)
        self.btn_check = _btn("Kiểm tra dữ liệu", win.check_data)
        self.btn_run = _btn("▶  XẾP THỜI KHÓA BIỂU", win.run_solve)
        self.btn_run.setMinimumHeight(44)
        f_ = self.btn_run.font(); f_.setBold(True); f_.setPointSize(f_.pointSize() + 2); self.btn_run.setFont(f_)
        self.btn_stop = _btn("■ Dừng và lấy kết quả tốt nhất", win.stop_solve)
        self.btn_stop.setEnabled(False)
        f.addRow(self.btn_check)
        f.addRow(self.btn_run)
        f.addRow(self.btn_stop)
        left.addWidget(g2)
        left.addStretch()
        w = QWidget(); w.setLayout(left); w.setMaximumWidth(460)
        lay.addWidget(w)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True)
        self.progress = QLabel()
        self.progress.setStyleSheet("font-weight:600; color:#1f5fa8")
        g3 = QGroupBox("Nhật ký")
        v3 = QVBoxLayout(g3); v3.addWidget(self.progress); v3.addWidget(self.log)
        lay.addWidget(g3, 1)

    def _move(self, d):
        r = self.prio.currentRow()
        if r < 0 or not (0 <= r + d < self.prio.count()):
            return
        it = self.prio.takeItem(r)
        self.prio.insertItem(r + d, it)
        self.prio.setCurrentRow(r + d)

    def load(self, p):
        self.prio.clear()
        for k in p["priority"]:
            self.prio.addItem(PREF_LABELS[k])
            self.prio.item(self.prio.count() - 1).setData(Qt.UserRole, k)
        self.limit.setValue(int(p.get("time_limit", 120)))

    def store(self, p):
        p["priority"] = [self.prio.item(i).data(Qt.UserRole) for i in range(self.prio.count())]
        p["time_limit"] = self.limit.value()


# =================================================================== Tab 6
class ResultTab(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.cells = {}
        lay = QVBoxLayout(self)
        hb = QHBoxLayout()
        hb.addWidget(QLabel("Xem theo:"))
        self.kind = QComboBox(); self.kind.addItems(["Giáo viên", "Lớp"])
        self.kind.currentIndexChanged.connect(self._fill_names)
        hb.addWidget(self.kind)
        self.name = QComboBox(); self.name.setMinimumWidth(240)
        self.name.currentIndexChanged.connect(self.show_grid)
        hb.addWidget(self.name)
        hb.addWidget(_btn("◀", lambda: self._step(-1)))
        hb.addWidget(_btn("▶", lambda: self._step(1)))
        hb.addSpacing(20)
        hb.addWidget(_btn("Đổi chỗ 2 ô đã chọn", self.swap,
                          "Giữ Ctrl (Mac: Cmd) và bấm 2 ô, rồi bấm nút này. Có thể chọn 1 tiết và 1 ô trống để chuyển tiết."))
        hb.addStretch()
        self.btn_export = _btn("Xuất Excel…", win.export_excel)
        self.btn_export.setMinimumHeight(34)
        hb.addWidget(self.btn_export)
        lay.addLayout(hb)
        self.warn = QLabel(); self.warn.setStyleSheet("color:#9a3412; font-weight:600")
        lay.addWidget(self.warn)
        sp = QSplitter()
        self.grid = QTableWidget()
        self.grid.setSelectionMode(QAbstractItemView.MultiSelection)
        self.grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.grid.setWordWrap(True)
        sp.addWidget(self.grid)
        right = QWidget(); rv = QVBoxLayout(right); rv.setContentsMargins(0, 0, 0, 0)
        self.stat = QLabel(); self.stat.setWordWrap(True)
        rv.addWidget(self.stat)
        rv.addWidget(QLabel("Nguyện vọng chưa đáp ứng:"))
        self.issues = QListWidget()
        rv.addWidget(self.issues)
        sp.addWidget(right)
        sp.setSizes([800, 320])
        lay.addWidget(sp, 1)

    def _step(self, d):
        i = self.name.currentIndex() + d
        if 0 <= i < self.name.count():
            self.name.setCurrentIndex(i)

    def refresh(self):
        self._fill_names()

    def _fill_names(self):
        p = self.win.p
        cur = self.name.currentText()
        self.name.blockSignals(True)
        self.name.clear()
        if self.kind.currentIndex() == 0:
            self.name.addItems([t["name"] for t in p["teachers"]])
        else:
            self.name.addItems([c for c, _, _ in model.all_classes(p)])
        i = self.name.findText(cur)
        self.name.setCurrentIndex(max(i, 0))
        self.name.blockSignals(False)
        self.show_grid()

    def show_grid(self):
        p = self.win.p
        res = p.get("result") or {}
        lessons = res.get("lessons") or []
        days = model.days_list(p)
        P = int(p["max_periods"])
        self.grid.clear()
        self.grid.setRowCount(2 * P)
        self.grid.setColumnCount(len(days))
        self.grid.setHorizontalHeaderLabels([f"Thứ {d}" for d in days])
        self.grid.setVerticalHeaderLabels([f"{SHIFT_NAMES[sh]} – Tiết {q}" for sh in ("S", "C") for q in range(1, P + 1)])
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.grid.verticalHeader().setDefaultSectionSize(44)
        self.cells = {}
        self.issues.clear()
        if not lessons:
            self.warn.setText("Chưa có thời khóa biểu. Vào tab 'Xếp lịch' và bấm 'Xếp thời khóa biểu'.")
            self.stat.setText("")
            return
        stale = res.get("input_hash") and res.get("input_hash") != input_hash(p)
        self.warn.setText("⚠ Dữ liệu đã thay đổi sau lần xếp gần nhất. Nên xếp lại để cập nhật." if stale else "")
        name = self.name.currentText()
        by_c, by_t = solver.build_tables(p, lessons)
        is_t = self.kind.currentIndex() == 0
        grid = (by_t if is_t else by_c).get(name, {})
        subj_idx = {s["name"]: i for i, s in enumerate(p["subjects"])}
        idx_of = {}
        for i, L in enumerate(lessons):
            if (is_t and L["teacher"] == name) or (not is_t and L["class"] == name):
                idx_of[(L["day"], L["shift"], L["period"])] = i
        for ri, (sh, q) in enumerate([(sh, q) for sh in ("S", "C") for q in range(1, P + 1)]):
            for ci, d in enumerate(days):
                k = (d, sh, q)
                v = grid.get(k)
                it = QTableWidgetItem()
                it.setTextAlignment(Qt.AlignCenter)
                if v:
                    sub = v[1] if is_t else model.short_name(v[1]) if v[1] else ""
                    it.setText(f"{v[0]}\n{sub}" if sub else v[0])
                    if v[0] in subj_idx:
                        it.setBackground(QBrush(QColor(SUBJECT_COLORS[subj_idx[v[0]] % len(SUBJECT_COLORS)])))
                    else:
                        it.setBackground(QBrush(QColor(FIXED_COLOR)))
                self.grid.setItem(ri, ci, it)
                self.cells[(ri, ci)] = (k, idx_of.get(k))
        ev = solver.evaluate(p, lessons)
        if is_t:
            st = ev["stats"].get(name, {})
            self.stat.setText(f"<b>{name}</b><br>{st.get('periods', 0)} tiết/tuần · {st.get('days', 0)} ngày · {st.get('sessions', 0)} buổi lên trường · "
                              f"{st.get('both_days', 0)} ngày dạy 2 buổi")
            for t, k, det in ev["issues"]:
                if t == name:
                    self.issues.addItem(f"{PREF_LABELS.get(k, k)}: {det}")
        else:
            self.stat.setText(f"<b>Lớp {name}</b>")
            for w in ev["class_warn"]:
                if w.startswith(f"Lớp {name} "):
                    self.issues.addItem(w)
        if not self.issues.count():
            self.issues.addItem("Đáp ứng đủ ✓")
        total = len(ev["issues"])
        st_txt = {"optimal": "tối ưu", "feasible": "tốt nhất tìm được"}.get(res.get("status"), res.get("status", ""))
        self.stat.setText(self.stat.text() + f"<br><br>Toàn trường: {total} nguyện vọng chưa đáp ứng "
                          f"(phương án {st_txt}). Danh sách đầy đủ có trong sheet 'Thống kê' khi xuất Excel.")

    def swap(self):
        p = self.win.p
        lessons = (p.get("result") or {}).get("lessons") or []
        sel = sorted({(i.row(), i.column()) for i in self.grid.selectedIndexes()})
        if len(sel) != 2:
            QMessageBox.information(self, APP_NAME, "Hãy chọn đúng 2 ô (bấm lần lượt vào 2 ô) rồi bấm 'Đổi chỗ'.")
            return
        (ka, ia), (kb, ib) = self.cells[sel[0]], self.cells[sel[1]]
        if ia is None and ib is None:
            QMessageBox.information(self, APP_NAME, "Cả 2 ô đều không có tiết học để đổi.")
            return
        errs = []
        if ia is not None:
            e = solver.check_move(p, lessons, ia, *kb, ignore=(ib,) if ib is not None else ())
            if e:
                errs.append(e)
        if ib is not None:
            e = solver.check_move(p, lessons, ib, *ka, ignore=(ia,) if ia is not None else ())
            if e:
                errs.append(e)
        if errs:
            QMessageBox.warning(self, APP_NAME, "Không đổi được:\n• " + "\n• ".join(errs))
            return
        for i, k in ((ia, kb), (ib, ka)):
            if i is not None:
                lessons[i]["day"], lessons[i]["shift"], lessons[i]["period"] = k
        self.win.mark_dirty()
        self.grid.clearSelection()
        self.show_grid()


# =================================================================== cửa sổ chính
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.path = None
        self.p = model.empty_project()
        self.saved = self._snapshot()
        self.thread = None
        self.worker = None
        self.resize(1280, 800)

        self.tabs = QTabWidget()
        self.school = SchoolTab()
        self.subjects = SubjectTab()
        self.teachers = TeacherTab(self)
        self.assign = AssignTab()
        self.solve = SolveTab(self)
        self.result = ResultTab(self)
        self.pages = [self.school, self.subjects, self.teachers, self.assign, self.solve, self.result]
        for w, name in zip(self.pages, ["1. Trường && lớp", "2. Môn học", "3. Giáo viên && nguyện vọng",
                                         "4. Phân công", "5. Xếp lịch", "6. Kết quả && xuất Excel"]):
            self.tabs.addTab(w, name)
        self.cur_tab = 0
        self.tabs.currentChanged.connect(self._tab_changed)
        self.setCentralWidget(self.tabs)
        self._menu()
        self.load_all()

    # ---------------- menu
    def _menu(self):
        m = self.menuBar().addMenu("&Tệp")
        for text, slot, key in [("Dự án mới", self.new, QKeySequence.New),
                                ("Mở…", self.open, QKeySequence.Open),
                                ("Lưu", self.save, QKeySequence.Save),
                                ("Lưu thành…", self.save_as, QKeySequence.SaveAs),
                                (None, None, None),
                                ("Mở dữ liệu mẫu (để dùng thử)", self.sample, None),
                                (None, None, None),
                                ("Xuất Excel thời khóa biểu…", self.export_excel, None),
                                ("Thoát", self.close, QKeySequence.Quit)]:
            if text is None:
                m.addSeparator()
                continue
            a = QAction(text, self)
            a.triggered.connect(slot)
            if key:
                a.setShortcut(key)
            m.addAction(a)
        h = self.menuBar().addMenu("&Trợ giúp")
        a = QAction("Hướng dẫn sử dụng", self)
        a.triggered.connect(self.help)
        h.addAction(a)

    def help(self):
        QMessageBox.information(self, "Hướng dẫn", (
            "Làm lần lượt theo các tab từ 1 đến 6:\n\n"
            "1. Trường & lớp: số lớp mỗi khối, khối học sáng/chiều, tiết chào cờ, sinh hoạt.\n"
            "2. Môn học: số tiết/tuần, môn học trái buổi, quy định Văn/Toán.\n"
            "3. Giáo viên: danh sách, chủ nhiệm, nguyện vọng, lịch bận (có thể nhập từ Excel).\n"
            "4. Phân công: ai dạy môn gì lớp nào.\n"
            "5. Xếp lịch: sắp thứ tự ưu tiên rồi bấm Xếp.\n"
            "6. Kết quả: xem, đổi chỗ tiết nếu cần, xuất Excel.\n\n"
            "Nhớ Lưu (Ctrl+S) để năm sau mở ra dùng lại."))

    # ---------------- đồng bộ dữ liệu
    def _snapshot(self):
        return json.dumps(self.p, sort_keys=True, ensure_ascii=False)

    def mark_dirty(self):
        self._title()

    def collect(self, only=None):
        """Ghi dữ liệu tab đang mở vào dự án (các tab khác đã ghi khi rời tab)."""
        w = self.pages[self.cur_tab if only is None else only]
        if hasattr(w, "store"):
            w.store(self.p)
        self._title()

    def load_all(self):
        for w in self.pages:
            if hasattr(w, "load"):
                w.load(self.p)
        self.result.refresh()
        self._title()

    def _tab_changed(self, i):
        self.collect(only=self.cur_tab)
        self.cur_tab = i
        w = self.pages[i]
        if hasattr(w, "load"):
            w.load(self.p)
        if w is self.result:
            self.result.refresh()

    def _title(self):
        name = os.path.basename(self.path) if self.path else "Chưa lưu"
        dirty = " *" if self._snapshot() != self.saved else ""
        self.setWindowTitle(f"{APP_NAME} – {name}{dirty}")

    # ---------------- tệp
    def _confirm_discard(self):
        self.collect(only=self.cur_tab)
        if self._snapshot() == self.saved:
            return True
        r = QMessageBox.question(self, APP_NAME, "Dữ liệu chưa được lưu. Lưu lại trước không?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return self.save()
        return r == QMessageBox.Discard

    def new(self):
        if self._confirm_discard():
            self.p, self.path = model.empty_project(), None
            self.saved = self._snapshot()
            self.load_all()
            self.tabs.setCurrentIndex(0)

    def sample(self):
        if self._confirm_discard():
            self.p, self.path = model.sample_project(), None
            self.saved = self._snapshot()
            self.load_all()
            self.tabs.setCurrentIndex(0)

    def open(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Mở dự án", "", "Dự án TKB (*.tkb *.json)")
        if not path:
            return
        try:
            self.p = model.load(path)
        except Exception as e:
            QMessageBox.critical(self, APP_NAME, f"Không mở được file:\n{e}")
            return
        self.path = path
        self.saved = self._snapshot()
        self.load_all()

    def save(self):
        if not self.path:
            return self.save_as()
        self.collect(only=self.cur_tab)
        try:
            model.save(self.p, self.path)
        except Exception as e:
            QMessageBox.critical(self, APP_NAME, f"Không lưu được:\n{e}")
            return False
        self.saved = self._snapshot()
        self._title()
        return True

    def save_as(self):
        path, _ = QFileDialog.getSaveFileName(self, "Lưu dự án", self.path or "TKB.tkb", "Dự án TKB (*.tkb)")
        if not path:
            return False
        if not path.lower().endswith((".tkb", ".json")):
            path += ".tkb"
        self.path = path
        return self.save()

    def closeEvent(self, e):
        if self.thread is not None:
            QMessageBox.information(self, APP_NAME, "Đang xếp lịch, hãy bấm Dừng trước khi thoát.")
            e.ignore()
            return
        if self._confirm_discard():
            e.accept()
        else:
            e.ignore()

    # ---------------- Excel mẫu
    def export_template(self):
        self.collect()
        path, _ = QFileDialog.getSaveFileName(self, "Lưu file mẫu", "Mau_GiaoVien_PhanCong.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        try:
            excel.export_template(self.p, path)
            QMessageBox.information(self, APP_NAME, "Đã lưu file mẫu. Điền xong thì bấm 'Nhập từ Excel'.")
        except Exception as e:
            QMessageBox.critical(self, APP_NAME, f"Không lưu được (file có đang mở trong Excel không?):\n{e}")

    def import_template(self):
        path, _ = QFileDialog.getOpenFileName(self, "Nhập giáo viên & phân công", "", "Excel (*.xlsx)")
        if not path:
            return
        try:
            ts, asg = excel.import_template(path)
        except Exception as e:
            QMessageBox.critical(self, APP_NAME, f"Không đọc được file:\n{e}")
            return
        if QMessageBox.question(self, APP_NAME, f"Đọc được {len(ts)} giáo viên và {len(asg)} dòng phân công.\n"
                                "Thay thế danh sách giáo viên và phân công hiện tại?") != QMessageBox.Yes:
            return
        self.collect()
        if ts:
            self.p["teachers"] = ts
        if asg:
            self.p["assign"] = asg
        self.load_all()

    # ---------------- xếp lịch
    def check_data(self, quiet=False):
        self.collect()
        errs, warns = solver.check(self.p)
        log = self.solve.log
        log.clear()
        if errs:
            log.appendPlainText("❌ CÓ LỖI CẦN SỬA TRƯỚC KHI XẾP:")
            for e in errs:
                log.appendPlainText("  • " + e)
        if warns:
            log.appendPlainText("\n⚠ Lưu ý:")
            for w in warns:
                log.appendPlainText("  • " + w)
        if not errs:
            log.appendPlainText(("\n" if warns else "") + "✅ Dữ liệu hợp lệ, có thể xếp lịch.")
        return not errs

    def run_solve(self):
        if not self.check_data():
            QMessageBox.warning(self, APP_NAME, "Dữ liệu còn lỗi, xem chi tiết trong ô Nhật ký.")
            return
        p = copy.deepcopy(self.p)
        p["result"] = None
        self.solve.log.appendPlainText(f"\nĐang xếp (tối đa {p['time_limit']} giây)… Có thể bấm Dừng bất cứ lúc nào.")
        self.solve.btn_run.setEnabled(False)
        self.solve.btn_stop.setEnabled(True)
        self.solve.progress.setText("Đang tìm phương án đầu tiên…")
        self.thread = QThread()
        self.worker = SolveWorker(p)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.log.connect(self._log_progress)
        self.worker.done.connect(self._solved)
        self.thread.start()

    def _log_progress(self, s):
        if s.startswith("Đã tìm được"):
            self.solve.progress.setText(s)
        else:
            self.solve.log.appendPlainText(s)

    def stop_solve(self):
        if self.worker:
            self.worker.stopped = True
            self.solve.log.appendPlainText("Đang dừng…")

    def _solved(self, r):
        self.thread.quit()
        self.thread.wait()
        self.thread = self.worker = None
        self.solve.btn_run.setEnabled(True)
        self.solve.btn_stop.setEnabled(False)
        log = self.solve.log
        if r["status"] == "error":
            log.appendPlainText("Lỗi chương trình:\n" + r["error"])
            QMessageBox.critical(self, APP_NAME, "Có lỗi khi xếp lịch, xem Nhật ký.")
            return
        if not r["lessons"]:
            msg = ("Không tìm được thời khóa biểu thỏa mãn mọi điều kiện bắt buộc." if r["status"] == "infeasible"
                   else "Chưa tìm được thời khóa biểu trong thời gian cho phép.")
            log.appendPlainText("\n❌ " + msg + "\nGợi ý: tăng thời gian chạy; giảm lịch bận của giáo viên; "
                                "kiểm tra số tiết/tuần; giảm 'buổi chính học ít nhất'; tăng số phòng/sân.")
            QMessageBox.warning(self, APP_NAME, msg + "\nXem gợi ý trong ô Nhật ký.")
            return
        r["input_hash"] = input_hash(self.p)
        self.p["result"] = r
        ev = solver.evaluate(self.p, r["lessons"])
        log.appendPlainText(f"\n✅ Xếp xong sau {r['seconds']} giây. "
                            f"Còn {len(ev['issues'])} nguyện vọng chưa đáp ứng (xem tab Kết quả).")
        self._title()
        self.tabs.setCurrentWidget(self.result)

    # ---------------- xuất Excel
    def export_excel(self):
        self.collect(only=self.cur_tab)
        r = self.p.get("result")
        if not r or not r.get("lessons"):
            QMessageBox.information(self, APP_NAME, "Chưa có thời khóa biểu. Hãy xếp lịch trước.")
            return
        default = f"TKB_{(self.p.get('year') or '').replace(' ', '')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Xuất Excel", default, "Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            excel.export(self.p, r["lessons"], path)
        except PermissionError:
            QMessageBox.critical(self, APP_NAME, "Không ghi được file. File này có đang mở trong Excel không? Đóng lại rồi thử lại.")
            return
        except Exception as e:
            QMessageBox.critical(self, APP_NAME, f"Lỗi khi xuất Excel:\n{e}")
            return
        if QMessageBox.question(self, APP_NAME, "Đã xuất xong. Mở file ngay?") == QMessageBox.Yes:
            _open_file(path)


def _open_file(path):
    import subprocess
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    f = app.font()
    f.setPointSize(max(f.pointSize(), 10))
    app.setFont(f)
    w = MainWindow()
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        try:
            w.p = model.load(sys.argv[1]); w.path = sys.argv[1]
            w.saved = w._snapshot(); w.load_all()
        except Exception:
            pass
    w.show()
    sys.exit(app.exec())
