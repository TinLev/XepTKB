"""Giao diện từng bước cho người dùng không rành máy tính (PySide6)."""
from __future__ import annotations

import collections
import copy
import hashlib
import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QMimeData, QObject, QPoint, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QDrag, QFont, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox,
                               QDialog, QDialogButtonBox, QFileDialog, QFrame, QGridLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QProgressBar, QPushButton, QRadioButton,
                               QScrollArea, QSpinBox, QSplitter, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from . import assign as A
from . import excel, importers, model, solver
from .dialogs import AssignTab, SchoolTab, SubjectTab
from .model import PREF_LABELS, SHIFT_NAMES

APP = "Xếp TKB Giáo viên"
ACCENT = "#1f5fa8"
INK = "#1b2430"        # màu chữ chính
MUTED = "#4f5b6b"      # chữ gợi ý
GOOD = "#d9f2e3"
BAD = "#fbdada"
SUBJECT_COLORS = ["#FDE2E4", "#E2ECE9", "#DDEBF7", "#FFF1C1", "#E8DFF5", "#FCE1C9", "#D5F0E3",
                  "#F1E3D3", "#E0F2F1", "#F8E1F4", "#E3F2C1", "#D9E7FF", "#FFE5B4", "#E6E6FA", "#F0E6D2", "#DDF3F5"]
FIXED_COLOR = "#E5E7EB"
STYLE = f"""
QWidget {{ font-size: 14px; }}
QToolTip {{ color: {INK}; background: #fffbe6; border: 1px solid #c9b458; padding: 4px; }}
QPushButton {{ padding: 7px 14px; border-radius: 6px; border: 1px solid #b8c4d6; background: #f5f7fb; color: {INK}; }}
QPushButton:hover {{ background: #e8eef8; }}
QPushButton:disabled {{ color: #9aa3b0; background: #f1f3f6; border-color: #d5dbe5; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: #184d8a; }}
QPushButton#primary:disabled {{ background: #9db5d4; color: white; }}
QPushButton#big {{ background: {ACCENT}; color: white; border: none; font-weight: 700; font-size: 18px; padding: 14px 28px; }}
QPushButton#big:hover {{ background: #184d8a; }}
QPushButton#big:disabled {{ background: #9db5d4; color: white; }}
QListWidget#steps {{ background: #eef2f8; border: none; font-size: 15px; outline: 0; }}
QListWidget#steps::item {{ padding: 14px 12px; border-radius: 6px; margin: 2px 6px; color: {INK}; }}
QListWidget#steps::item:hover:!selected {{ background: #dfe7f3; }}
QListWidget#steps::item:selected {{ background: {ACCENT}; color: white; }}
QLabel#h1 {{ font-size: 22px; font-weight: 700; color: {INK}; }}
QLabel#hint {{ color: {MUTED}; }}
QFrame#drop {{ border: 2px dashed #9fb3cf; border-radius: 10px; background: #f7f9fc; }}
QFrame#drop[ok="true"] {{ border: 2px solid #3a9a5b; background: #eef8f1; }}
"""



def light_palette():
    """Bảng màu sáng cố định: giao diện giống nhau dù máy đang bật Dark Mode hay không."""
    pal = QPalette()
    C, G = QPalette.ColorRole, QPalette.ColorGroup
    for role, col in ((C.Window, "#f6f8fb"), (C.WindowText, INK), (C.Base, "#ffffff"), (C.AlternateBase, "#f3f6fa"),
                      (C.Text, INK), (C.Button, "#f5f7fb"), (C.ButtonText, INK), (C.BrightText, "#b42318"),
                      (C.Highlight, "#cfe0f5"), (C.HighlightedText, INK), (C.ToolTipBase, "#fffbe6"),
                      (C.ToolTipText, INK), (C.PlaceholderText, "#8a94a3"), (C.Link, ACCENT),
                      (C.Light, "#ffffff"), (C.Midlight, "#e9edf3"), (C.Mid, "#c5cdd8"), (C.Dark, "#9aa3b0"),
                      (C.Shadow, "#6b7480")):
        pal.setColor(role, QColor(col))
    for role in (C.WindowText, C.Text, C.ButtonText):
        pal.setColor(G.Disabled, role, QColor("#9aa3b0"))
    return pal


def apply_theme(app):
    app.setStyle("Fusion")
    app.setPalette(light_palette())
    app.setStyleSheet(STYLE)


DOCS = Path.home() / "Documents" / "XepTKB"
AUTOSAVE = DOCS / "tu_dong_luu.tkb"
KEEP_BACKUPS = 40
SNAPSHOT_MINUTES = 10        # đang làm việc: cứ 10 phút cất thêm một bản (nếu có thay đổi)
BACKUP_TAGS = {"dang_lam": "trước khi mở / đưa file khác vào", "ban_goc": "bản gốc của file đã mở",
               "lan_truoc": "lần làm việc trước", "dinh_ky": "tự động trong lúc làm việc",
               "truoc_xep": "trước khi xếp lại TKB", "truoc_chia": "trước khi chia / sửa phân công",
               "khan_cap": "lúc phần mềm gặp lỗi", "hong": "file bị hỏng (không mở được)"}


def backup_dir():
    return DOCS / "sao_luu"


def backup_file(src, tag="truoc"):
    """Cất một bản của file src vào thư mục sao_luu (giữ KEEP_BACKUPS bản mới nhất). Không bao giờ gây lỗi."""
    try:
        src = Path(src)
        if not src.exists():
            return
        d = backup_dir()
        d.mkdir(parents=True, exist_ok=True)
        dst = d / f"{time.strftime('%Y-%m-%d_%H-%M-%S')}_{tag}_{src.stem}.tkb"
        n = 1
        while dst.exists():                         # hai bản trong cùng một giây: không ghi đè lên nhau
            n += 1
            dst = dst.with_name(f"{dst.stem[:-2] if n > 2 else dst.stem}-{n}.tkb")
        shutil.copy2(src, dst)
        for old in sorted(d.glob("*.tkb"))[:-KEEP_BACKUPS]:
            old.unlink()
        return dst
    except Exception:
        return None


def list_backups():
    """[(đường dẫn, 'ngày giờ · lý do')] mới nhất trước; bỏ qua file hỏng."""
    out = []
    for f in sorted(backup_dir().glob("*.tkb"), reverse=True):
        tag = next((k for k in BACKUP_TAGS if f.name[19:].startswith(f"_{k}_")), None)
        if tag == "hong":
            continue
        try:
            when = time.strftime("%d/%m/%Y %H:%M", time.strptime(f.name[:19], "%Y-%m-%d_%H-%M-%S"))
        except ValueError:
            when = f.name
        out.append((f, f"{when}  ·  {BACKUP_TAGS.get(tag, 'bản sao lưu')}"))
    return out


def _btn(text, slot=None, kind=None, tip=None):
    b = QPushButton(text)
    if kind:
        b.setObjectName(kind)
    if slot:
        b.clicked.connect(slot)
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b


def _h1(text):
    l = QLabel(text)
    l.setObjectName("h1")
    return l


def _hint(text):
    l = QLabel(text)
    l.setObjectName("hint")
    l.setWordWrap(True)
    return l


def input_hash(p):
    q = {k: v for k, v in p.items() if k not in ("result", "time_limit")}
    return hashlib.md5(json.dumps(q, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Worker(QObject):
    done = Signal(object)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            r = self.fn()
        except Exception:
            r = {"error": traceback.format_exc()}
        self.done.emit(r)


def run_bg(owner, fn, on_done):
    """Chạy fn ở luồng nền, xong gọi on_done(kết quả) ở luồng giao diện."""
    th = QThread(owner)
    w = Worker(fn)
    w.moveToThread(th)
    th.started.connect(w.run)

    def fin(r):
        th.quit()
        th.wait()
        owner._bg.remove((th, w))
        on_done(r)
    w.done.connect(fin)
    if not hasattr(owner, "_bg"):
        owner._bg = []
    owner._bg.append((th, w))
    th.start()


# =================================================================== Bước 1: đưa file vào
class DropZone(QFrame):
    picked = Signal(str)

    def __init__(self, title, sub, filt):
        super().__init__()
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.filt = filt
        self.setMinimumHeight(130)
        self.setCursor(Qt.PointingHandCursor)
        v = QVBoxLayout(self)
        self.t = QLabel(title)
        self.t.setStyleSheet(f"font-size:17px; font-weight:600; color:{INK}")
        self.s = QLabel(sub)
        self.s.setObjectName("hint")
        self.s.setWordWrap(True)
        for w in (self.t, self.s):
            w.setAlignment(Qt.AlignCenter)
            v.addWidget(w)

    def set_file(self, path, ok=True, msg=None):
        self.setProperty("ok", "true" if ok else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.s.setText(("✓ " if ok else "✗ ") + (msg or os.path.basename(path)))

    def mousePressEvent(self, e):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn file", str(Path.home()), self.filt)
        if path:
            self.picked.emit(path)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            self.picked.emit(urls[0].toLocalFile())


class ImportPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.gv = None
        self.pc_path = None
        self.periods = None
        self.pccm = None
        lay = QVBoxLayout(self)
        lay.addWidget(_h1("Bước 1. Đưa file vào"))
        lay.addWidget(_hint("Bấm vào ô hoặc kéo file thả vào ô. Phần mềm tự đọc lớp, khối học sáng/chiều, "
                            "giáo viên chủ nhiệm, danh sách giáo viên và số tiết mỗi môn."))
        row = QHBoxLayout()
        self.dz_gv = DropZone("📄  File giáo viên chủ nhiệm", "Word hoặc Excel – danh sách chủ nhiệm kỳ mới",
                              "Word/Excel (*.docx *.xlsx)")
        self.dz_pc = DropZone("📊  File PCCM kỳ trước", "Excel – để biết giáo viên, số tiết, khối thường dạy",
                              "Excel (*.xlsx)")
        self.dz_gv.picked.connect(self.load_gv)
        self.dz_pc.picked.connect(self.load_pc)
        row.addWidget(self.dz_gv)
        row.addWidget(self.dz_pc)
        lay.addLayout(row)
        hb = QHBoxLayout()
        hb.addWidget(QLabel("Số tiết các môn lấy theo cột:"))
        self.col = QComboBox()
        self.col.setMinimumWidth(200)
        self.col.currentIndexChanged.connect(self._reparse)
        hb.addWidget(self.col)
        hb.addStretch()
        lay.addLayout(hb)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet(f"font-size:15px; padding:8px; background:#eef4fb; color:{INK}; border-radius:6px")
        self.summary.setVisible(False)
        lay.addWidget(self.summary)
        sp = QSplitter()
        g1 = QGroupBox("Cần kiểm tra")
        v1 = QVBoxLayout(g1)
        self.issues = QListWidget()
        self.issues.setWordWrap(True)
        v1.addWidget(self.issues)
        sp.addWidget(g1)
        g2 = QGroupBox("Giáo viên mới (có trong danh sách chủ nhiệm nhưng không có trong PCCM)")
        v2 = QVBoxLayout(g2)
        v2.addWidget(_hint("Chọn môn và số tiết dự kiến để phần mềm phân công cho người này."))
        self.newt = QTableWidget(0, 3)
        self.newt.setHorizontalHeaderLabels(["Họ tên", "Môn dạy", "Số tiết"])
        self.newt.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.newt.verticalHeader().setVisible(False)
        v2.addWidget(self.newt)
        sp.addWidget(g2)
        lay.addWidget(sp, 1)
        hb2 = QHBoxLayout()
        hb2.addWidget(_hint("Đã có dự án lưu từ trước? Vào menu Tệp → Mở."))
        hb2.addStretch()
        self.btn_apply = _btn("Dùng dữ liệu này  ▶", self.apply, "primary")
        self.btn_apply.setEnabled(False)
        hb2.addWidget(self.btn_apply)
        lay.addLayout(hb2)

    # ---- đọc file
    def load_gv(self, path):
        if path.lower().endswith(".xlsx") and self._looks_pccm(path):
            return self.load_pc(path)
        try:
            self.gv = importers.read_gvcn(path)
        except Exception as e:
            self.dz_gv.set_file(path, False, f"Không đọc được: {e}")
            return
        n = sum(len(v) for v in self.gv["classes"].values())
        if not n:
            self.dz_gv.set_file(path, False, "Không thấy lớp nào trong file này")
            self.gv = None
            return
        self.dz_gv.set_file(path, True, f"{os.path.basename(path)} – {n} lớp, {len(self.gv['gvcn'])} GV chủ nhiệm")
        self._reparse()

    def _looks_pccm(self, path):
        try:
            return bool(importers.read_pccm(path, {}, {})["teachers"])
        except Exception:
            return False

    def load_pc(self, path):
        try:
            per = importers.read_periods(path)
        except Exception as e:
            self.dz_pc.set_file(path, False, f"Không đọc được: {e}")
            return
        if not per:
            self.dz_pc.set_file(path, False, "Không thấy bảng số tiết các môn trong file")
            return
        self.pc_path = path
        self.periods = per
        self.col.blockSignals(True)
        self.col.clear()
        self.col.addItems(list(per))
        self.col.setCurrentIndex(len(per) - 1)
        self.col.blockSignals(False)
        self._reparse()

    def _reparse(self):
        self.issues.clear()
        if self.pc_path and self.periods:
            label = self.col.currentText()
            classes = self.gv["classes"] if self.gv else {}
            self.pccm = importers.read_pccm(self.pc_path, self.periods[label], classes)
            self.dz_pc.set_file(self.pc_path, True, f"{os.path.basename(self.pc_path)} – {len(self.pccm['teachers'])} giáo viên")
        if not (self.gv and self.pccm):
            return
        names = [t["name"] for t in self.pccm["teachers"]]
        new = []
        for c, nm in self.gv["gvcn"].items():
            hit, sure = importers.match_name(nm, names)
            if not hit:
                new.append(nm)
            elif not sure:
                self._issue(f"Đã ghép tên '{nm}' (file chủ nhiệm) với '{hit}' (PCCM). Nếu sai, sửa tên trong file rồi đưa vào lại.", warn=True)
        for x in self.gv["issues"]:
            self._issue(x)
        for x in self.pccm["issues"]:
            self._issue("PCCM – " + x, warn=True)
        if not self.issues.count():
            self._issue("Không có vấn đề gì. ✓", ok=True)
        subs = [s for s in importers.SUBJECT_ORDER if s in self.periods[self.col.currentText()]]
        self.newt.setRowCount(0)
        for nm in new:
            r = self.newt.rowCount()
            self.newt.insertRow(r)
            it = QTableWidgetItem(nm)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.newt.setItem(r, 0, it)
            cb = QComboBox()
            cb.addItems(["(chưa chọn)"] + subs)
            self.newt.setCellWidget(r, 1, cb)
            sp = QSpinBox()
            sp.setRange(0, 30)
            sp.setValue(12)
            self.newt.setCellWidget(r, 2, sp)
        shifts = ", ".join(f"khối {g} học {SHIFT_NAMES[s].lower()}" for g, s in sorted(self.gv["shift"].items()))
        n = sum(len(v) for v in self.gv["classes"].values())
        self.summary.setText(f"Đã đọc <b>{n} lớp</b> ({shifts}), <b>{len(self.pccm['teachers'])} giáo viên</b> trong PCCM, "
                             f"<b>{len(self.gv['gvcn'])} giáo viên chủ nhiệm</b>"
                             + (f", trong đó <b>{len(new)} người mới</b>." if new else "."))
        self.summary.setVisible(True)
        self.btn_apply.setEnabled(True)

    def _issue(self, text, warn=False, ok=False):
        it = QListWidgetItem(("✓ " if ok else "⚠ " if warn else "✗ ") + text)
        it.setForeground(QBrush(QColor("#2e7d4f" if ok else "#9a5b00" if warn else "#b42318")))
        self.issues.addItem(it)

    def apply(self):
        extra = []
        for r in range(self.newt.rowCount()):
            s = self.newt.cellWidget(r, 1).currentText()
            extra.append({"name": self.newt.item(r, 0).text(),
                          "subjects": [] if s.startswith("(") else [s], "target": self.newt.cellWidget(r, 2).value()})
        missing = [e["name"] for e in extra if not e["subjects"]]
        if missing and QMessageBox.question(self, APP, "Chưa chọn môn cho: " + ", ".join(missing) +
                                            ".\nNhững người này sẽ chưa được phân công. Vẫn tiếp tục?") != QMessageBox.Yes:
            return
        base = model.empty_project()
        keep = self.win.p
        for k in ("school", "year", "days", "max_periods", "min_main_lessons", "max_trai", "room_tin", "san",
                  "fixed", "day_rules", "gvcn_days", "time_limit"):
            if k in keep and keep.get("grades") and any(g["classes"] for g in keep["grades"]):
                base[k] = copy.deepcopy(keep[k])
        res = importers.build_project(self.gv, self.periods[self.col.currentText()], self.pccm, base, extra)
        p = res["project"]
        if not p.get("school"):
            p["school"] = self._guess_school()
        # giữ ô tick nhà xa/con nhỏ đã chọn trước đó
        old = {t["name"]: t.get("prefs", {}) for t in keep.get("teachers", [])}
        for t in p["teachers"]:
            if t["name"] in old:
                t["prefs"] = {"con_nho": bool(old[t["name"]].get("con_nho")), "o_xa": bool(old[t["name"]].get("o_xa"))}
        self.win.backup_current()
        self.win.set_project(p, keep_path=False)
        self.win.go(1)

    def _guess_school(self):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(self.pc_path, read_only=True, data_only=True)
            for ws in wb.worksheets:
                for row in ws.iter_rows(max_row=4, values_only=True):
                    for v in row:
                        if v and "TRƯỜNG" in str(v).upper():
                            return str(v).strip()
        except Exception:
            pass
        return ""

    def refresh(self):
        pass


# =================================================================== Bước 2: giáo viên
class TeacherPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.loading = False
        lay = QVBoxLayout(self)
        lay.addWidget(_h1("Bước 2. Giáo viên"))
        lay.addWidget(_hint("Chỉ cần tick <b>Nhà xa</b> hoặc <b>Con nhỏ</b> cho những ai cần. Mọi thứ khác phần mềm tự tối ưu: "
                            "số ngày lên trường theo số tiết, tránh tiết trống, GVCN có tiết lớp mình vào thứ 2 và thứ 6…"))
        hb = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Tìm giáo viên…")
        self.search.textChanged.connect(self._filter)
        hb.addWidget(self.search, 1)
        hb.addWidget(QLabel("Với những người đang chọn:"))
        hb.addWidget(_btn("Tick Nhà xa", lambda: self._bulk(4, True)))
        hb.addWidget(_btn("Tick Con nhỏ", lambda: self._bulk(5, True)))
        hb.addWidget(_btn("Bỏ tick", lambda: (self._bulk(4, False), self._bulk(5, False))))
        lay.addLayout(hb)
        self.t = QTableWidget(0, 6)
        self.t.setHorizontalHeaderLabels(["Họ tên", "Môn", "Chủ nhiệm", "Số tiết kỳ trước", "Nhà xa", "Con nhỏ"])
        h = self.t.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for c, w in ((2, 100), (3, 130), (4, 90), (5, 90)):
            self.t.setColumnWidth(c, w)
        self.t.verticalHeader().setVisible(False)
        self.t.setAlternatingRowColors(True)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.itemChanged.connect(self._changed)
        lay.addWidget(self.t, 1)
        self.count = _hint("")
        lay.addWidget(self.count)

    def refresh(self):
        self.loading = True
        p = self.win.p
        self.t.setRowCount(0)
        for t in p["teachers"]:
            r = self.t.rowCount()
            self.t.insertRow(r)
            subs = ", ".join(t.get("subjects") or ([t["subj1"]] if t.get("subj1") else [])) or "(chưa rõ)"
            for c, v in enumerate([t["name"], subs, t.get("gvcn", ""), str(t.get("target") or "")]):
                it = QTableWidgetItem(v)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if c >= 2:
                    it.setTextAlignment(Qt.AlignCenter)
                self.t.setItem(r, c, it)
            for c, k in ((4, "o_xa"), (5, "con_nho")):
                it = QTableWidgetItem()
                it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                it.setCheckState(Qt.Checked if t.get("prefs", {}).get(k) else Qt.Unchecked)
                self.t.setItem(r, c, it)
        self.loading = False
        self._count()
        self._filter(self.search.text())

    def _changed(self, it):
        if self.loading or it.column() not in (4, 5):
            return
        t = self.win.p["teachers"][it.row()]
        t.setdefault("prefs", {})["o_xa" if it.column() == 4 else "con_nho"] = it.checkState() == Qt.Checked
        self._count()
        self.win.changed()

    def _bulk(self, col, on):
        rows = {i.row() for i in self.t.selectedIndexes()}
        if not rows:
            QMessageBox.information(self, APP, "Hãy bấm chọn một hoặc nhiều giáo viên trước (giữ Ctrl để chọn nhiều).")
            return
        for r in rows:
            self.t.item(r, col).setCheckState(Qt.Checked if on else Qt.Unchecked)

    def _filter(self, text):
        f = importers._fold(text)
        for r in range(self.t.rowCount()):
            self.t.setRowHidden(r, bool(f) and f not in importers._fold(self.t.item(r, 0).text()))

    def _count(self):
        p = self.win.p
        nx = sum(1 for t in p["teachers"] if t.get("prefs", {}).get("o_xa"))
        cn = sum(1 for t in p["teachers"] if t.get("prefs", {}).get("con_nho"))
        self.count.setText(f"{len(p['teachers'])} giáo viên · {nx} nhà xa · {cn} con nhỏ")


class PeriodsBox(QGroupBox):
    """Bảng số tiết/tuần của từng môn theo khối: soát lại và sửa tại chỗ. Dùng ở Bước 3 và Bước 4."""
    edited = Signal()

    def __init__(self, win):
        super().__init__("Số tiết/tuần của từng môn theo khối")
        self.win = win
        self.loading = False
        v = QVBoxLayout(self)
        self.hint = _hint("")
        v.addWidget(self.hint)
        self.t = QTableWidget()
        self.t.verticalHeader().setVisible(False)
        self.t.itemChanged.connect(self._per_changed)
        v.addWidget(self.t, 1)

    TRAI_BG = "#FFF1C1"      # ô môn học trái buổi

    def refresh(self):
        """Hàng = môn, cột = khối; 3 hàng cuối: tổng, buổi chính (so với số chỗ trống), trái buổi."""
        p = self.win.p
        ctx = solver.Ctx(p)
        grades = p["grades"]
        subs = p["subjects"]
        self.loading = True
        t = self.t
        t.clear()
        t.setColumnCount(1 + len(grades))
        t.setRowCount(len(subs) + 3)
        t.setHorizontalHeaderLabels(["Môn"] + [f"Khối {g['name']}\n({SHIFT_NAMES[g['shift']].lower()}, {len(g['classes'])} lớp)"
                                               for g in grades])
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        bold = QFont()
        bold.setBold(True)

        def cell(r, c, text, edit=False, bg=None, fg=None, b=False, tip=""):
            it = QTableWidgetItem(text)
            it.setTextAlignment((Qt.AlignLeft if c == 0 else Qt.AlignHCenter) | Qt.AlignVCenter)
            if not edit:
                it.setFlags(Qt.ItemIsEnabled)
            if bg:
                it.setBackground(QBrush(QColor(bg)))
            it.setForeground(QBrush(QColor(fg or INK)))
            if b:
                it.setFont(bold)
            it.setToolTip(tip)
            t.setItem(r, c, it)

        tot = [0] * len(grades)
        main = [0] * len(grades)
        for r, s in enumerate(subs):
            cell(r, 0, s["name"])
            for c, g in enumerate(grades):
                try:
                    n = int(s["periods"].get(g["name"], 0) or 0)
                except (TypeError, ValueError):
                    n = 0
                trai = g["name"] in s.get("trai_grades", [])
                tot[c] += n
                if not trai:
                    main[c] += n
                cell(r, 1 + c, str(n) if n else "–", edit=True, bg=self.TRAI_BG if trai and n else None,
                     fg=None if n else "#9aa3b0",
                     tip=("Học trái buổi. " if trai else "") + "Bấm đúp để sửa số tiết/tuần.")
        R = len(subs)
        over = []
        for c, g in enumerate(grades):
            fixed_days = collections.Counter(f["day"] for f in ctx.fixed if f["shift"] == g["shift"])
            cap = sum(min(ctx.P - fixed_days.get(d, 0), ctx.day_rule(d)[1]) for d in ctx.days)
            bad = main[c] > cap
            if bad and g["classes"]:
                over.append(f"khối {g['name']} ({main[c]}/{cap})")
            cell(R, 1 + c, str(tot[c]), bg="#eef2f8", b=True)
            cell(R + 1, 1 + c, f"{main[c]} / {cap}", bg=BAD if bad else "#eef2f8", b=True,
                 tip=f"Buổi chính có {cap} chỗ trống/tuần (đã trừ chào cờ, sinh hoạt). "
                     + ("Đang vượt: giảm số tiết hoặc cho một môn học trái buổi." if bad else "Còn đủ chỗ."))
            cell(R + 2, 1 + c, str(tot[c] - main[c]), bg=self.TRAI_BG, b=True)
        for i, lab in enumerate(["Tổng số tiết/tuần", "Buổi chính / số chỗ trống", "Trái buổi"]):
            cell(R + i, 0, lab, bg="#eef2f8" if i < 2 else self.TRAI_BG, b=True)
        t.resizeRowsToContents()
        self.hint.setText(f"<b>{len(subs)} môn.</b> Bấm đúp vào ô để sửa số tiết; ô vàng là môn học trái buổi. "
                              + (f"<span style='color:#b42318'><b>Buổi chính đang quá tải: {', '.join(over)}.</b></span>"
                                 if over else "Buổi chính của các khối đều đủ chỗ ✓"))
        self.loading = False

    def _per_changed(self, it):
        p = self.win.p
        r, c = it.row(), it.column()
        if self.loading or c == 0 or r >= len(p["subjects"]):
            return
        txt = it.text().strip().replace("–", "0") or "0"
        if txt.isdigit() and int(txt) <= 2 * len(model.days_list(p)):
            s, g = p["subjects"][r], p["grades"][c - 1]["name"]
            if int(s["periods"].get(g, 0) or 0) != int(txt):
                s["periods"][g] = int(txt)
                self.win.changed()
        else:
            QMessageBox.information(self, APP, "Số tiết/tuần phải là số từ 0 đến "
                                               f"{2 * len(model.days_list(p))}.")
        QTimer.singleShot(0, self.edited.emit)    # trang chứa bảng sẽ vẽ lại (tổng, kiểm tra dữ liệu)


# =================================================================== Bước 3: phân công
class AssignPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.addWidget(_h1("Bước 3. Phân công chuyên môn"))
        lay.addWidget(_hint("Phần mềm tự chia lớp cho giáo viên, dựa vào số tiết và khối mỗi người thường dạy ở kỳ trước. "
                            "Soát số tiết từng môn, tick những yêu cầu muốn áp dụng rồi bấm <b>Chia phân công</b>."))
        top = QHBoxLayout()
        g = QGroupBox("Yêu cầu")
        v = QVBoxLayout(g)
        self.opts = {}
        for k, label, default in A.ASSIGN_OPTIONS:
            cb = QCheckBox(label)
            cb.setChecked(default)
            self.opts[k] = cb
            v.addWidget(cb)
        top.addWidget(g, 3)
        right = QVBoxLayout()
        self.btn = _btn("⚙  Chia phân công", self.run, "big")
        right.addWidget(self.btn)
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setVisible(False)
        right.addWidget(self.busy)
        right.addWidget(_btn("✎  Sửa tay bảng phân công…", self.edit))
        right.addWidget(_btn("⬇  Xuất PCCM ra Excel…", self.win.export_pccm))
        right.addStretch()
        top.addLayout(right, 1)
        lay.addLayout(top)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        tabs = QTabWidget()
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Giáo viên", "Phân công (kiểu ghi PCCM)", "Số tiết", "Kỳ trước"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 210)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tabs.addTab(self.table, "Bảng phân công")
        self.changes = QListWidget()
        tabs.addTab(self.changes, "Thay đổi so với kỳ trước")
        self.warn = QListWidget()
        self.warn.setWordWrap(True)
        tabs.addTab(self.warn, "Cần lưu ý")
        self.per = PeriodsBox(win)
        self.per.edited.connect(self._periods_edited)
        tabs.addTab(self.per, "Số tiết từng môn theo khối")
        self.tabs = tabs
        lay.addWidget(tabs, 1)

    def refresh(self, entering=True):
        p = self.win.p
        st = p.get("assign_state") or {}
        for k, cb in self.opts.items():
            if k in st.get("opts", {}):
                cb.setChecked(st["opts"][k])
        self.table.setRowCount(0)
        for t in p["teachers"]:
            r = self.table.rowCount()
            self.table.insertRow(r)
            txt, n = excel.pccm_school_text(p, t["name"])
            tg = int(t.get("target") or 0)
            for c, v in enumerate([t["name"], txt or "(chưa phân công)", str(n), str(tg or "")]):
                it = QTableWidgetItem(v)
                if c >= 2:
                    it.setTextAlignment(Qt.AlignCenter)
                if c == 2 and tg and abs(n - tg) >= 2:
                    it.setBackground(QBrush(QColor(BAD)))
                self.table.setItem(r, c, it)
        self.table.resizeRowsToContents()
        self.changes.clear()
        self.changes.addItems(st.get("changes", []) or ["(chưa có)"])
        self.warn.clear()
        ws = st.get("issues", [])
        self.warn.addItems(ws or ["Không có ✓"])
        if p["assign"]:
            if entering:
                self.tabs.setCurrentIndex(0)
            self.status.setText(f"✓ Đã có phân công: {len(p['assign'])} dòng. "
                                f"{len(st.get('changes', []))} thay đổi so với kỳ trước, {len(ws)} điểm cần lưu ý.")
        else:
            self.status.setText("Chưa có phân công. Soát lại <b>số tiết từng môn theo khối</b> ở bảng dưới (bấm đúp để sửa), "
                                "rồi bấm <b>Chia phân công</b>.")
            self.tabs.setCurrentWidget(self.per)
        self.per.refresh()

    def _periods_edited(self):
        self.refresh(entering=False)
        if self.win.p["assign"]:
            self.status.setText("<span style='color:#9a5b00'><b>⚠ Số tiết vừa thay đổi.</b> Số tiết của giáo viên đã được tính lại "
                                "ở Bảng phân công; nên bấm <b>Chia phân công</b> lại để chia cho cân.</span>")

    def run(self):
        p = self.win.p
        opts = {k: cb.isChecked() for k, cb in self.opts.items()}
        if p["assign"] and QMessageBox.question(self, APP, "Chia lại sẽ thay bảng phân công hiện tại. Tiếp tục?") != QMessageBox.Yes:
            return
        self.btn.setEnabled(False)
        self.busy.setVisible(True)
        self.status.setText("Đang chia phân công… (khoảng 30 giây)")
        snap = copy.deepcopy(p)
        run_bg(self, lambda: A.auto_assign(snap, opts, time_limit=30), lambda r: self._done(r, opts))

    def _done(self, r, opts):
        self.btn.setEnabled(True)
        self.busy.setVisible(False)
        if r.get("error"):
            QMessageBox.critical(self, APP, "Có lỗi khi chia phân công:\n" + r["error"][-800:])
            return
        if not r.get("ok"):
            QMessageBox.warning(self, APP, "\n".join(r.get("issues", [])) or "Không chia được.")
            return
        p = self.win.p
        if p["assign"]:
            self.win.backup_current("truoc_chia")
        p["assign"] = r["assign"]
        p["assign_state"] = {"opts": opts, "changes": r["changes"], "issues": r["issues"]}
        p["result"] = None
        self.win.changed()
        self.refresh()
        self.tabs.setCurrentIndex(0)

    def edit(self):
        p = self.win.p
        if not p["assign"]:
            QMessageBox.information(self, APP, "Hãy bấm Chia phân công trước, sau đó mới sửa tay.")
            return
        d = QDialog(self)
        d.setWindowTitle("Sửa tay bảng phân công")
        d.resize(1200, 700)
        v = QVBoxLayout(d)
        tab = AssignTab()
        tab.load(p)
        v.addWidget(tab)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Lưu thay đổi")
        bb.button(QDialogButtonBox.Cancel).setText("Huỷ")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        v.addWidget(bb)
        if d.exec() == QDialog.Accepted:
            self.win.backup_current("truoc_chia")
            tab.store(p)
            p["result"] = None
            self.win.changed()
            self.refresh()


# =================================================================== Bước 4: quy định
class RulesPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.addWidget(_h1("Bước 4. Quy định của trường"))
        lay.addWidget(_hint("Đã điền sẵn theo quy định của trường. Bình thường không cần sửa gì, bấm Tiếp theo."))
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.RichText)
        self.text.setStyleSheet(f"font-size:15px; line-height:150%; background:white; color:{INK}; padding:14px; border-radius:8px")
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.text)
        sp = QSplitter()
        sp.addWidget(sc)
        # bảng số tiết mỗi môn theo khối: để soát lại và sửa ngay tại chỗ
        self.per = PeriodsBox(win)
        self.per.edited.connect(self.refresh)
        sp.addWidget(self.per)
        sp.setSizes([480, 560])
        lay.addWidget(sp, 3)
        hb = QHBoxLayout()
        hb.addWidget(_btn("⚙  Chỉnh nâng cao…", self.advanced))
        hb.addStretch()
        lay.addLayout(hb)
        g = QGroupBox("Kiểm tra dữ liệu")
        v = QVBoxLayout(g)
        self.check = QListWidget()
        self.check.setWordWrap(True)
        v.addWidget(self.check)
        lay.addWidget(g, 2)

    def refresh(self):
        p = self.win.p
        days = model.days_list(p)
        sh = "; ".join(f"khối {g['name']} học {SHIFT_NAMES[g['shift']].lower()} ({len(g['classes'])} lớp)" for g in p["grades"])
        fixed = "; ".join(f"{f['label']} – thứ {f['day']} buổi {SHIFT_NAMES[f['shift']].lower()} tiết {f['period']}" for f in p["fixed"])
        trai = sorted({s["name"] for s in p["subjects"] if s["trai_grades"]})
        tin = next((s for s in p["subjects"] if s["name"] == "Tin học"), None)
        modes = [f"{s['name']}: {model.DOUBLE_MODES[s['double']].lower()}" for s in p["subjects"] if s["double"] != "khong"]
        special = "; ".join(f"thứ {r['day']} buổi chính {r['min_main']}–{r['max_main']} tiết" for r in p.get("day_rules", []))
        items = [
            f"Học từ <b>thứ 2 đến thứ {days[-1]}</b>, mỗi buổi tối đa {p['max_periods']} tiết, buổi chính ít nhất {p['min_main_lessons']} tiết.",
            f"{sh[:1].upper() + sh[1:]}.",
            f"Tiết cố định: {fixed}.",
            f"Học trái buổi (tối đa {p['max_trai']} tiết/buổi): {', '.join(trai)}"
            + (f"; Tin học trái buổi ở khối {', '.join(tin['trai_grades'])}" if tin and tin['trai_grades'] else "") + ".",
            "Quy định môn: " + "; ".join(modes) + ".",
            f"Phòng Tin: {p.get('room_tin', 1)} lớp/tiết. Sân thể dục: tối đa {p.get('san', 2)} lớp/tiết.",
            f"GVCN có tiết dạy lớp mình vào thứ {', '.join(str(d) for d in p.get('gvcn_days', []))}.",
        ]
        if special:
            items.append(f"Ngày đặc biệt: {special}.")
        self.text.setText("<ul>" + "".join(f"<li style='margin-bottom:8px'>{x}</li>" for x in items) + "</ul>")
        self.per.refresh()
        self.check.clear()
        errs, warns = solver.check(p)
        for e in errs:
            it = QListWidgetItem("✗ " + e)
            it.setForeground(QBrush(QColor("#b42318")))
            self.check.addItem(it)
        for w in warns:
            it = QListWidgetItem("⚠ " + w)
            it.setForeground(QBrush(QColor("#9a5b00")))
            self.check.addItem(it)
        if not errs and not warns:
            it = QListWidgetItem("✓ Dữ liệu hợp lệ, sẵn sàng xếp thời khóa biểu.")
            it.setForeground(QBrush(QColor("#2e7d4f")))
            self.check.addItem(it)

    def advanced(self):
        p = self.win.p
        d = QDialog(self)
        d.setWindowTitle("Chỉnh nâng cao")
        d.resize(1100, 750)
        v = QVBoxLayout(d)
        tabs = QTabWidget()
        st, su = SchoolTab(), SubjectTab()
        st.load(p)
        su.load(p)
        tabs.addTab(st, "Trường, lớp, tiết cố định")
        tabs.addTab(su, "Môn học")
        v.addWidget(tabs)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Lưu")
        bb.button(QDialogButtonBox.Cancel).setText("Huỷ")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        v.addWidget(bb)
        if d.exec() == QDialog.Accepted:
            st.store(p)
            su.store(p)
            self.win.changed()
            self.refresh()


# =================================================================== Bước 5: xếp lịch
class SolvePage(QWidget):
    LEVELS = [("Nhanh – tối đa 1 phút", 60), ("Tốt – tối đa 3 phút (nên dùng)", 180), ("Rất tốt – tối đa 10 phút", 600)]

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.stop_flag = False
        self.t0 = 0
        lay = QVBoxLayout(self)
        lay.addWidget(_h1("Bước 5. Xếp thời khóa biểu"))
        lay.addWidget(_hint("Chọn mức độ rồi bấm nút. Phần mềm tự dừng sớm khi kết quả không còn cải thiện; "
                            "trong lúc chờ có thể bấm Dừng để lấy kết quả tốt nhất đến lúc đó."))
        self.info = {}
        self.keep = False
        hb = QHBoxLayout()
        hb.addWidget(QLabel("Mức độ:"))
        self.level = QComboBox()
        for t, _ in self.LEVELS:
            self.level.addItem(t)
        self.level.setCurrentIndex(1)
        hb.addWidget(self.level)
        hb.addStretch()
        lay.addLayout(hb)
        self.btn = _btn("▶  XẾP THỜI KHÓA BIỂU", self.run, "big")
        lay.addWidget(self.btn, 0, Qt.AlignLeft)
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        self.bar.setMinimumHeight(26)
        lay.addWidget(self.bar)
        self.msg = QLabel()
        self.msg.setStyleSheet("font-size:16px")
        self.msg.setWordWrap(True)
        lay.addWidget(self.msg)
        self.btn_stop = _btn("■  Dừng và lấy kết quả", self.stop)
        self.btn_stop.setVisible(False)
        lay.addWidget(self.btn_stop, 0, Qt.AlignLeft)
        lay.addStretch()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def refresh(self):
        r = self.win.p.get("result")
        if r and r.get("lessons") and not self.timer.isActive():
            self.msg.setText("✓ Đã có thời khóa biểu. Xếp lại nếu bạn vừa thay đổi dữ liệu, hoặc sang bước 6 để xem.")

    def run(self, keep=False):
        """keep=True: tối ưu lại từ TKB đang có, giữ nguyên các tiết đã ghim."""
        if self.timer.isActive():
            return
        p = self.win.p
        keep = bool(keep) and bool((p.get("result") or {}).get("lessons"))
        errs, _ = solver.check(p)
        if errs:
            QMessageBox.warning(self, APP, "Dữ liệu còn lỗi, chưa xếp được:\n\n• " + "\n• ".join(errs[:8]) +
                                "\n\nXem chi tiết ở Bước 4.")
            return
        self.limit = self.LEVELS[self.level.currentIndex()][1]
        snap = copy.deepcopy(p)
        snap["time_limit"] = self.limit
        snap["result"] = None
        cur = copy.deepcopy(p["result"]["lessons"]) if keep else None
        self.keep = keep
        self.info = info = {}
        self.stop_flag = False
        self.t0 = time.time()
        self.btn.setEnabled(False)
        self.btn_stop.setVisible(True)
        self.bar.setVisible(True)
        self.bar.setRange(0, self.limit)
        self.timer.start(500)
        self._tick()
        h = input_hash(p)
        run_bg(self, lambda: solver.solve(snap, stop=lambda: self.stop_flag, info=info, keep=cur),
               lambda r: self._done(r, h, keep))

    def _tick(self):
        el = int(time.time() - self.t0)
        self.bar.setValue(min(el, self.limit))
        left = max(self.limit - el, 0)
        if self.stop_flag:
            return
        what = "tối ưu lại (giữ các tiết đã ghim)" if self.keep else "xếp"
        if self.info.get("n"):
            self.msg.setText(f"✓ Đã có thời khóa biểu dùng được, đang cải thiện tiếp (lần thứ {self.info['n']}).<br>"
                             f"Còn tối đa {left // 60} phút {left % 60} giây – không muốn chờ thì bấm "
                             f"<b>Dừng và lấy kết quả</b>.")
        else:
            self.msg.setText(f"Đang {what}: tìm phương án đầu tiên… ({el} giây)")

    def stop(self):
        self.stop_flag = True
        self.msg.setText("Đang dừng, chờ vài giây…")

    def _done(self, r, h, keep=False):
        self.timer.stop()
        self.btn.setEnabled(True)
        self.btn_stop.setVisible(False)
        self.bar.setVisible(False)
        if r.get("error"):
            self.msg.setText("Có lỗi khi xếp lịch.")
            QMessageBox.critical(self, APP, r["error"][-800:])
            return
        if not r.get("lessons"):
            if keep:
                self.msg.setText("✗ Không tối ưu lại được khi giữ nguyên các tiết đã ghim (TKB cũ vẫn còn nguyên). "
                                 "Hãy bỏ ghim bớt ở Bước 6 rồi thử lại.")
                QMessageBox.warning(self, APP, "Không tối ưu lại được khi giữ nguyên các tiết đã ghim.\n\n"
                                               "Có thể một tiết ghim đang phạm quy định (xem «Điểm chưa tối ưu» ở Bước 6).\n"
                                               "Hãy bỏ ghim bớt rồi thử lại. Thời khóa biểu cũ vẫn còn nguyên.")
                self.win.go(5)
            else:
                self.msg.setText("✗ Không tìm được thời khóa biểu thỏa mãn các điều kiện bắt buộc. "
                                 "Hãy thử mức 'Rất tốt', hoặc xem lại Bước 4.")
            return
        r["input_hash"] = h
        r.pop("history", None)
        old = (self.win.p.get("result") or {}).get("lessons")
        if old:
            self.win.backup_current("truoc_xep")
        self.win.p["result"] = r
        if keep and old:
            self.win.undo.append(old)          # Ctrl+Z quay về TKB trước khi tối ưu lại
        else:
            self.win.undo.clear()
        ev = solver.evaluate(self.win.p, r["lessons"])
        why = " (tự dừng sớm vì kết quả không còn cải thiện)" if r.get("early_stop") else ""
        self.msg.setText(f"✓ {'Tối ưu lại' if keep else 'Xếp'} xong sau {r['seconds']:.0f} giây{why}. "
                         f"Còn {len(ev['issues'])} điểm chưa tối ưu (xem ở bước 6).")
        lost = r.pop("lost_pins", None) or []
        if lost:
            QMessageBox.warning(self, APP, f"Có {len(lost)} tiết ghim không giữ được vì phạm quy định bắt buộc "
                                           "(VD làm lớp có tiết trống giữa buổi, hoặc sai quy định tiết đôi):\n\n• "
                                           + "\n• ".join(lost[:10]) + ("\n…" if len(lost) > 10 else "") +
                                           "\n\nCác tiết này đã được xếp vào chỗ hợp lệ. Bấm Hoàn tác nếu muốn quay lại như cũ.")
        self.win.changed()
        self.win.go(5)


# =================================================================== Bước 6: xem & xuất
class Grid(QTableWidget):
    """Lưới TKB: bấm chọn 1 tiết rồi bấm ô xanh (hoặc kéo thả) để chuyển/đổi tiết."""
    moved = Signal(int, object, object)     # chỉ số tiết, ô đích (d, sh, q), chỉ số tiết ở ô đích (hoặc None)

    def __init__(self, page):
        super().__init__()
        self.page = page
        self.cells = {}
        self.base_bg = {}
        self.picked = None
        self.press = None
        self.valid = {}
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setWordWrap(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setMouseTracking(True)

    def mousePressEvent(self, e):
        idx = self.indexAt(e.position().toPoint())
        if not idx.isValid():
            return
        rc = (idx.row(), idx.column())
        if e.button() == Qt.RightButton:           # chuột phải: ghim / bỏ ghim tiết
            li = self.cells.get(rc, (None, None))[1]
            self.clear_pick()
            if li is not None:
                self.page.toggle_pin(li)
            return
        if self.picked is not None:
            if rc in self.valid and self.valid[rc] == "":
                self._apply(rc)
            else:
                self.clear_pick()
            return
        k, li = self.cells.get(rc, (None, None))
        if li is not None:
            self.press = (e.position().toPoint(), rc)
            self.pick(rc)

    def mouseMoveEvent(self, e):
        if self.press and (e.position().toPoint() - self.press[0]).manhattanLength() > 12 and self.picked is not None:
            drag = QDrag(self)
            md = QMimeData()
            md.setText("tiet")
            drag.setMimeData(md)
            self.press = None
            drag.exec(Qt.MoveAction)
        else:
            idx = self.indexAt(e.position().toPoint())
            if idx.isValid() and self.picked is not None:
                reason = self.valid.get((idx.row(), idx.column()))
                self.setToolTip("Thả vào đây được" if reason == "" else (reason or ""))

    def mouseReleaseEvent(self, e):
        self.press = None

    def dragEnterEvent(self, e):
        e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction()

    def dropEvent(self, e):
        idx = self.indexAt(e.position().toPoint())
        if idx.isValid() and self.valid.get((idx.row(), idx.column())) == "":
            self._apply((idx.row(), idx.column()))
        else:
            self.clear_pick()
        e.acceptProposedAction()

    def pick(self, rc):
        p = self.page.win.p
        lessons = p["result"]["lessons"]
        k0, i0 = self.cells[rc]
        self.picked = rc
        self.valid = {}
        for rc2, (k, j) in self.cells.items():
            if rc2 == rc:
                continue
            e1 = solver.check_move(p, lessons, i0, *k, ignore=(j,) if j is not None else ())
            e2 = solver.check_move(p, lessons, j, *k0, ignore=(i0,)) if (j is not None and not e1) else ""
            if j is None and self.item(*rc2) and self.item(*rc2).text() and not e1:
                e1 = "Ô này là tiết cố định."
            self.valid[rc2] = e1 or e2
        for rc2, reason in self.valid.items():
            it = self.item(*rc2)
            if it:
                it.setBackground(QBrush(QColor(GOOD if reason == "" else BAD)))
                it.setToolTip("Bấm (hoặc thả) vào đây để chuyển/đổi tiết" if reason == "" else reason)
        it = self.item(*rc)
        it.setBackground(QBrush(QColor("#ffd966")))
        self.page.hint.setText("Đã chọn 1 tiết. Bấm vào <b style='color:#2e7d4f'>ô xanh</b> để chuyển/đổi chỗ, "
                               "bấm chỗ khác để huỷ. Rê chuột lên ô đỏ để xem lý do.")

    def clear_pick(self):
        self.picked = None
        self.valid = {}
        for rc, bg in self.base_bg.items():
            it = self.item(*rc)
            if it:
                it.setBackground(bg)
                it.setToolTip("")
        self.page.hint.setText(self.page.HINT)

    def _apply(self, rc):
        k0, i0 = self.cells[self.picked]
        k, j = self.cells[rc]
        self.picked = None
        self.moved.emit(i0, k, j)


class ViewPage(QWidget):
    HINT = ("Bấm vào một tiết rồi bấm ô xanh để đổi chỗ (hoặc kéo thả). Tiết đã chỉnh được ghim 📌; "
            "chuột phải vào tiết để ghim/bỏ ghim. Ctrl+Z để hoàn tác.")

    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(_h1("Bước 6. Xem và xuất"))
        top.addStretch()
        top.addWidget(_btn("↶ Hoàn tác", self.win.do_undo))
        top.addWidget(_btn("⬇  Xuất TKB toàn trường", self.win.export_school, "primary"))
        top.addWidget(_btn("⬇  Xuất PCCM", self.win.export_pccm, "primary"))
        top.addWidget(_btn("⬇  TKB tất cả giáo viên", self.win.export_all_teachers,
                           tip="Mỗi giáo viên một trang, để in phát cho từng người"))
        lay.addLayout(top)
        self.warn = QLabel()
        self.warn.setStyleSheet("color:#9a3412; font-weight:600")
        lay.addWidget(self.warn)
        sp = QSplitter()
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        hb = QHBoxLayout()
        self.r_t = QRadioButton("Giáo viên")
        self.r_c = QRadioButton("Lớp")
        self.r_t.setChecked(True)
        self.r_t.toggled.connect(self._fill)
        hb.addWidget(self.r_t)
        hb.addWidget(self.r_c)
        lv.addLayout(hb)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Tìm…")
        self.search.textChanged.connect(self._filter)
        lv.addWidget(self.search)
        self.names = QListWidget()
        self.names.currentItemChanged.connect(lambda *a: self.show())
        lv.addWidget(self.names)
        sp.addWidget(left)
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(6, 0, 0, 0)
        hh = QHBoxLayout()
        self.title = QLabel()
        self.title.setStyleSheet(f"font-size:20px; font-weight:700; color:{INK}")
        hh.addWidget(self.title)
        hh.addStretch()
        self.btn_one = _btn("⬇  Xuất file của người này", self.export_one, "primary")
        hh.addWidget(self.btn_one)
        rv.addLayout(hh)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setStyleSheet(f"font-size:14px; color:{INK}")
        rv.addWidget(self.info)
        self.grid = Grid(self)
        self.grid.moved.connect(self.win.move_lesson)
        rv.addWidget(self.grid, 3)
        self.hint = QLabel(self.HINT)
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        rv.addWidget(self.hint)
        ro = QHBoxLayout()
        self.pin_lbl = QLabel()
        ro.addWidget(self.pin_lbl)
        ro.addStretch()
        self.btn_unpin = _btn("Bỏ ghim tất cả", self.unpin_all)
        ro.addWidget(self.btn_unpin)
        ro.addWidget(_btn("✨  Tối ưu lại (giữ tiết đã ghim)", self.reoptimize, "primary",
                          tip="Giữ nguyên các tiết có 📌, phần mềm xếp lại các tiết còn lại cho hợp lý nhất.\n"
                              "Không ưng thì bấm Hoàn tác để quay về như cũ."))
        rv.addLayout(ro)
        rv.addWidget(QLabel("Điểm chưa tối ưu:"))
        self.issues = QListWidget()
        self.issues.setMaximumHeight(130)
        rv.addWidget(self.issues)
        sp.addWidget(right)
        sp.setSizes([280, 1000])
        lay.addWidget(sp, 1)
        self.ev = None

    def refresh(self):
        p = self.win.p
        r = p.get("result") or {}
        self.ev = solver.evaluate(p, r["lessons"]) if r.get("lessons") else None
        stale = r.get("input_hash") and r.get("input_hash") != input_hash(p)
        self.warn.setText("⚠ Dữ liệu đã thay đổi sau lần xếp gần nhất, nên xếp lại ở Bước 5." if stale else "")
        self._fill()

    def _fill(self):
        p = self.win.p
        cur = self.names.currentItem().data(Qt.UserRole) if self.names.currentItem() else None
        self.names.blockSignals(True)
        self.names.clear()
        if self.r_t.isChecked():
            self.btn_one.setText("⬇  Xuất TKB của thầy/cô này")
            for t in p["teachers"]:
                st = (self.ev or {}).get("stats", {}).get(t["name"], {})
                sub = ", ".join(t.get("subjects") or [])[:28]
                it = QListWidgetItem(f"{t['name']}\n   {sub + ' · ' if sub else ''}{st.get('periods', 0)} tiết")
                it.setData(Qt.UserRole, t["name"])
                self.names.addItem(it)
        else:
            self.btn_one.setText("⬇  Xuất TKB lớp này")
            for c, g, sh in model.all_classes(p):
                it = QListWidgetItem(f"Lớp {c}   ({SHIFT_NAMES[sh].lower()})")
                it.setData(Qt.UserRole, c)
                self.names.addItem(it)
        self.names.blockSignals(False)
        row = 0
        for i in range(self.names.count()):
            if self.names.item(i).data(Qt.UserRole) == cur:
                row = i
        self.names.setCurrentRow(row)
        self._filter(self.search.text())
        self.show()

    def _filter(self, text):
        f = importers._fold(text)
        for i in range(self.names.count()):
            it = self.names.item(i)
            it.setHidden(bool(f) and f not in importers._fold(it.text()))

    def current(self):
        it = self.names.currentItem()
        return it.data(Qt.UserRole) if it else None

    def show(self):
        p = self.win.p
        g = self.grid
        g.clear()
        g.picked = None
        days = model.days_list(p)
        P = int(p["max_periods"])
        g.setRowCount(2 * P)
        g.setColumnCount(len(days))
        g.setHorizontalHeaderLabels([f"Thứ {d}" for d in days])
        g.setVerticalHeaderLabels([f"{SHIFT_NAMES[sh]} {q}" for sh in ("S", "C") for q in range(1, P + 1)])
        g.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        g.verticalHeader().setMinimumSectionSize(34)
        g.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
        g.cells, g.base_bg = {}, {}
        self.issues.clear()
        name = self.current()
        lessons = (p.get("result") or {}).get("lessons") or []
        if not name:
            return
        is_t = self.r_t.isChecked()
        if not lessons:
            self.title.setText(name if is_t else f"Lớp {name}")
            self.info.setText("Chưa có thời khóa biểu. Hãy xếp ở Bước 5.")
            return
        by_c, by_t = solver.build_tables(p, lessons)
        grid = (by_t if is_t else by_c).get(name, {})
        sidx = {s["name"]: i for i, s in enumerate(p["subjects"])}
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
                it.setForeground(QBrush(QColor(INK)))
                if v:
                    sub = v[1] if is_t else model.short_name(v[1]) if v[1] else ""
                    pin = "📌 " if k in idx_of and lessons[idx_of[k]].get("pin") else ""
                    it.setText(f"{pin}{v[0]}\n{sub}" if sub else pin + v[0])
                    it.setBackground(QBrush(QColor(SUBJECT_COLORS[sidx[v[0]] % len(SUBJECT_COLORS)] if v[0] in sidx else FIXED_COLOR)))
                g.setItem(ri, ci, it)
                g.base_bg[(ri, ci)] = it.background()
                g.cells[(ri, ci)] = (k, idx_of.get(k))
        ev = self.ev or solver.evaluate(p, lessons)
        if is_t:
            t = next(x for x in p["teachers"] if x["name"] == name)
            st = ev["stats"].get(name, {})
            tags = [x for x, on in (("Nhà xa", t["prefs"].get("o_xa")), ("Con nhỏ", t["prefs"].get("con_nho"))) if on]
            self.title.setText(name + (f"  ·  {' · '.join(tags)}" if tags else ""))
            txt, n = excel.pccm_school_text(p, name)
            off = ", ".join(f"thứ {d}" for d in st.get("off_days", [])) or "không có"
            self.info.setText(
                f"<b>Phân công:</b> {txt or '(không)'}<br>"
                f"<b>{st.get('periods', 0)} tiết/tuần</b> · lên trường <b>{st.get('days', 0)} ngày</b> "
                f"(hợp lý: {st.get('target_days', 0)}) · ngày nghỉ: <b>{off}</b> · dạy cả 2 buổi: {st.get('both_days', 0)} ngày"
                + (f" · <b>Chủ nhiệm {t['gvcn']}</b>" if t.get("gvcn") else ""))
            for tn, k, det in ev["issues"]:
                if tn == name:
                    self.issues.addItem(f"{PREF_LABELS.get(k, k)}: {det}")
        else:
            gv = next((t["name"] for t in p["teachers"] if t.get("gvcn") == name), "")
            self.title.setText(f"Lớp {name}")
            self.info.setText(f"GV chủ nhiệm: <b>{gv or '(chưa có)'}</b>")
            for w in ev["class_warn"]:
                if w.startswith(f"Lớp {name} ") or w.startswith(f"Lớp {name}:"):
                    self.issues.addItem(w)
        if not self.issues.count():
            self.issues.addItem("Không có ✓")
        self.hint.setText(self.HINT)
        npin = sum(1 for L in lessons if L.get("pin"))
        self.pin_lbl.setText(f"📌 Đang ghim {npin} tiết (toàn trường)" if npin else "Chưa ghim tiết nào")
        self.btn_unpin.setEnabled(bool(npin))

    def _lessons(self):
        return (self.win.p.get("result") or {}).get("lessons") or []

    def toggle_pin(self, i):
        lessons = self._lessons()
        self.win.undo.append(copy.deepcopy(lessons))
        if lessons[i].pop("pin", None) is None:
            lessons[i]["pin"] = True
        self.win.changed()
        self.show()

    def unpin_all(self):
        lessons = self._lessons()
        self.win.undo.append(copy.deepcopy(lessons))
        for L in lessons:
            L.pop("pin", None)
        self.win.changed()
        self.show()

    def reoptimize(self):
        if not self._lessons():
            QMessageBox.information(self, APP, "Chưa có thời khóa biểu. Hãy xếp ở Bước 5.")
            return
        self.win.go(4)
        self.win.pages[4].run(keep=True)

    def export_one(self):
        name = self.current()
        if not name:
            return
        if self.r_t.isChecked():
            self.win.export_teacher(name)
        else:
            self.win.export_class(name)


# =================================================================== cửa sổ chính
class MainWindow(QMainWindow):
    STEPS = ["1. Đưa file vào", "2. Giáo viên", "3. Phân công", "4. Quy định trường", "5. Xếp TKB", "6. Xem và xuất"]

    def __init__(self):
        super().__init__()
        self.p = model.empty_project()
        self.path = None
        self.undo = []
        self.last_snapshot = time.time()
        self.snapshot_hash = ""
        self.save_failed = False
        self.setMinimumSize(900, 600)
        scr = QApplication.primaryScreen().availableGeometry()
        w = max(980, min(1320, int(scr.width() * 0.92)))
        h = max(640, min(860, int(scr.height() * 0.92)))
        self.resize(w, h)
        self.move(scr.x() + (scr.width() - w) // 2, scr.y() + (scr.height() - h) // 2)
        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        self.steps = QListWidget()
        self.steps.setObjectName("steps")
        self.steps.setFixedWidth(220)
        self.steps.addItems(self.STEPS)
        self.steps.currentRowChanged.connect(self._step)
        h.addWidget(self.steps)
        right = QVBoxLayout()
        right.setContentsMargins(16, 12, 16, 12)
        self.stack = QStackedWidget()
        self.pages = [ImportPage(self), TeacherPage(self), AssignPage(self), RulesPage(self), SolvePage(self), ViewPage(self)]
        for pg in self.pages:
            self.stack.addWidget(pg)
        right.addWidget(self.stack, 1)
        nav = QHBoxLayout()
        self.back = _btn("◀  Quay lại", lambda: self.go(self.stack.currentIndex() - 1))
        self.next = _btn("Tiếp theo  ▶", lambda: self.go(self.stack.currentIndex() + 1), "primary")
        nav.addWidget(self.back)
        nav.addStretch()
        self.saved_lbl = QLabel()
        self.saved_lbl.setObjectName("hint")
        nav.addWidget(self.saved_lbl)
        nav.addStretch()
        nav.addWidget(self.next)
        right.addLayout(nav)
        h.addLayout(right, 1)
        self.setCentralWidget(central)
        self._menu()
        QShortcut(QKeySequence.Undo, self, self.do_undo)
        self.autosave_timer = QTimer(self)
        self.autosave_timer.setSingleShot(True)
        self.autosave_timer.timeout.connect(self.autosave)
        self.steps.setCurrentRow(0)
        self._title()

    def _menu(self):
        m = self.menuBar().addMenu("&Tệp")
        for text, slot, key in [("Dự án mới", self.new, QKeySequence.New), ("Mở…", self.open, QKeySequence.Open),
                                ("Lưu", self.save, QKeySequence.Save), ("Lưu thành…", self.save_as, QKeySequence.SaveAs),
                                (None, None, None),
                                ("Khôi phục bản sao lưu…", self.restore, None),
                                ("Mở thư mục sao lưu", self.open_backups, None),
                                (None, None, None), ("Thoát", self.close, QKeySequence.Quit)]:
            if text is None:
                m.addSeparator()
                continue
            a = QAction(text, self)
            a.triggered.connect(slot)
            if key:
                a.setShortcut(key)
            m.addAction(a)
        hm = self.menuBar().addMenu("&Trợ giúp")
        a = QAction("Hướng dẫn", self)
        a.triggered.connect(lambda: QMessageBox.information(self, "Hướng dẫn", (
            "Làm lần lượt 6 bước ở cột bên trái:\n\n"
            "1. Kéo file chủ nhiệm và file PCCM kỳ trước vào.\n"
            "2. Tick Nhà xa / Con nhỏ cho giáo viên cần ưu tiên.\n"
            "3. Bấm Chia phân công (có thể sửa tay).\n"
            "4. Xem quy định của trường (thường không cần sửa).\n"
            "5. Bấm Xếp thời khóa biểu.\n"
            "6. Bấm tên giáo viên để xem TKB, đổi tiết, xuất Excel.\n\n"
            f"Công việc được tự động lưu vào:\n{AUTOSAVE}")))
        hm.addAction(a)

    # ---------------- điều hướng
    def go(self, i):
        if 0 <= i < len(self.pages):
            if self.steps.currentRow() == i:
                self._step(i)                  # đang đứng sẵn ở bước này (VD vừa mở dự án khác): vẫn phải vẽ lại
            else:
                self.steps.setCurrentRow(i)

    def _step(self, i):
        if i < 0:
            return
        if i >= 1 and not self.p["teachers"]:
            QMessageBox.information(self, APP, "Hãy đưa file vào ở Bước 1 trước (hoặc mở dự án đã lưu: Tệp → Mở).")
            self.steps.blockSignals(True)
            self.steps.setCurrentRow(0)
            self.steps.blockSignals(False)
            i = 0
        if i == 4 and not self.p["assign"]:
            QMessageBox.information(self, APP, "Chưa có phân công. Hãy làm Bước 3 trước.")
            self.steps.blockSignals(True)
            self.steps.setCurrentRow(2)
            self.steps.blockSignals(False)
            i = 2
        self.stack.setCurrentIndex(i)
        self.pages[i].refresh()
        self.back.setEnabled(i > 0)
        self.next.setVisible(i < len(self.pages) - 1 and i != 0)
        self.autosave()

    def set_project(self, p, keep_path=True):
        self.p = model.normalize(p)
        if not keep_path:
            self.path = None
        self.undo = []
        self.changed()

    def changed(self):
        self._title()
        self.autosave_timer.start(800)

    def _title(self):
        nm = os.path.basename(self.path) if self.path else "Dự án chưa đặt tên"
        self.setWindowTitle(f"{APP} – {nm}")

    # ---------------- lưu
    def autosave(self):
        if not self.p["teachers"]:
            return
        try:
            DOCS.mkdir(parents=True, exist_ok=True)
            model.save(self.p, str(AUTOSAVE))
            if self.path:
                model.save(self.p, self.path)
            self.saved_lbl.setText(f"Đã tự lưu lúc {time.strftime('%H:%M')}")
            self.save_failed = False
            if time.time() - self.last_snapshot > SNAPSHOT_MINUTES * 60:      # bản sao lưu định kỳ
                self.last_snapshot = time.time()
                h = input_hash(self.p) + str(len(self.undo))
                if h != self.snapshot_hash:
                    self.snapshot_hash = h
                    backup_file(AUTOSAVE, "dinh_ky")
        except Exception as e:
            self.saved_lbl.setText(f"⚠ Không tự lưu được: {e}")
            if not self.save_failed:            # báo rõ một lần, không để người dùng làm tiếp mà không biết
                self.save_failed = True
                QMessageBox.warning(self, APP, f"Không tự lưu được công việc:\n{e}\n\n"
                                               "Kiểm tra ổ đĩa còn trống không, rồi dùng Tệp → Lưu thành… để lưu sang chỗ khác.")

    def backup_current(self, tag="dang_lam"):
        """Gọi trước mỗi thao tác thay thế dữ liệu đang có: cất một bản vào thư mục sao_luu."""
        if not self.p["teachers"]:
            return
        try:
            DOCS.mkdir(parents=True, exist_ok=True)
            model.save(self.p, str(AUTOSAVE))
        except Exception:
            return
        backup_file(AUTOSAVE, tag)
        self.last_snapshot = time.time()

    def open_backups(self):
        backup_dir().mkdir(parents=True, exist_ok=True)
        _open_file(str(backup_dir()))

    def restore(self):
        """Tệp → Khôi phục bản sao lưu…: chọn một bản theo ngày giờ để mở lại."""
        items = list_backups()
        if not items:
            QMessageBox.information(self, APP, "Chưa có bản sao lưu nào.")
            return
        d = QDialog(self)
        d.setWindowTitle("Khôi phục bản sao lưu")
        d.resize(560, 460)
        v = QVBoxLayout(d)
        v.addWidget(_hint("Chọn một bản rồi bấm Khôi phục. Công việc đang làm cũng được cất thành một bản sao lưu, "
                          "nên luôn quay lại được."))
        lst = QListWidget()
        lst.addItems([label for _, label in items])
        lst.setCurrentRow(0)
        lst.itemDoubleClicked.connect(lambda *_: d.accept())
        v.addWidget(lst, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Khôi phục")
        bb.button(QDialogButtonBox.Cancel).setText("Huỷ")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        v.addWidget(bb)
        if d.exec() == QDialog.Accepted and lst.currentRow() >= 0:
            self.open_path(str(items[lst.currentRow()][0]), as_copy=True)

    def new(self):
        if QMessageBox.question(self, APP, "Bắt đầu dự án mới?\nDự án hiện tại được cất một bản trong thư mục sao lưu "
                                           "(Tệp → Mở thư mục sao lưu).") == QMessageBox.Yes:
            self.backup_current()
            self.p = model.empty_project()
            self.path = None
            self.undo = []
            self.go(0)
            self._title()

    def open(self):
        path, _ = QFileDialog.getOpenFileName(self, "Mở dự án", str(DOCS), "Dự án TKB (*.tkb *.json)")
        if path:
            self.open_path(path)

    def open_path(self, path, as_copy=False):
        """as_copy=True: mở nội dung nhưng không gắn với file đó (dùng khi khôi phục bản sao lưu)."""
        try:
            p = model.load(path)
            if not isinstance(p, dict) or not isinstance(p.get("teachers"), list):
                raise ValueError("file không đúng định dạng dự án TKB")
        except Exception as e:
            QMessageBox.critical(self, APP, f"Không mở được file (có thể file bị hỏng):\n{e}\n\n"
                                            "Có thể lấy lại bản cũ ở menu Tệp → Khôi phục bản sao lưu…")
            return False
        self.backup_current()
        as_copy = as_copy or path == str(AUTOSAVE)
        if not as_copy:
            backup_file(path, "ban_goc")       # file này sẽ được tự lưu đè khi làm việc: giữ lại bản gốc
        self.path = None if as_copy else path
        self.set_project(p)
        self.go(5 if (p.get("result") or {}).get("lessons") else 1 if p["teachers"] else 0)
        return True

    def save(self):
        if not self.path:
            return self.save_as()
        model.save(self.p, self.path)
        self._title()
        return True

    def save_as(self):
        DOCS.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Lưu dự án", str(DOCS / "TKB.tkb"), "Dự án TKB (*.tkb)")
        if not path:
            return False
        if not path.lower().endswith(".tkb"):
            path += ".tkb"
        self.path = path
        return self.save()

    def _running(self):
        return any(getattr(pg, "_bg", None) for pg in self.pages)

    def closeEvent(self, e):
        if self._running():
            if QMessageBox.question(self, APP, "Phần mềm đang xếp lịch / chia phân công.\n"
                                               "Dừng lại và thoát? (Kết quả tốt nhất đến lúc này vẫn được lưu.)") != QMessageBox.Yes:
                e.ignore()
                return
            self.pages[4].stop_flag = True
            self.hide()
            while self._running():                 # chờ luồng nền dừng hẳn rồi mới thoát, tránh treo/văng
                QApplication.processEvents()
                time.sleep(0.05)
        self.autosave()
        e.accept()

    # ---------------- sửa TKB
    def move_lesson(self, i, k, j):
        lessons = self.p["result"]["lessons"]
        self.undo.append(copy.deepcopy(lessons))
        old = (lessons[i]["day"], lessons[i]["shift"], lessons[i]["period"])
        lessons[i]["day"], lessons[i]["shift"], lessons[i]["period"] = k
        lessons[i]["pin"] = True                   # tiết chỉnh tay được ghim: «Tối ưu lại» sẽ giữ nguyên chỗ
        if j is not None:
            lessons[j]["day"], lessons[j]["shift"], lessons[j]["period"] = old
            lessons[j]["pin"] = True
        self.changed()
        pg = self.pages[5]
        pg.ev = solver.evaluate(self.p, lessons)
        pg.show()

    def do_undo(self):
        if not self.undo:
            self.saved_lbl.setText("Không còn gì để hoàn tác.")
            return
        self.p["result"]["lessons"] = self.undo.pop()
        self.changed()
        if self.stack.currentIndex() == 5:
            self.pages[5].refresh()

    # ---------------- xuất
    def _ask(self, default):
        DOCS.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Lưu file Excel", str(DOCS / default), "Excel (*.xlsx)")
        if path and not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        return path

    def _do_export(self, fn, default, need_tkb=True):
        if need_tkb and not (self.p.get("result") or {}).get("lessons"):
            QMessageBox.information(self, APP, "Chưa có thời khóa biểu. Hãy xếp ở Bước 5.")
            return
        path = self._ask(default)
        if not path:
            return
        try:
            fn(path)
        except PermissionError:
            QMessageBox.critical(self, APP, "Không ghi được file. File này đang mở trong Excel? Đóng lại rồi thử lại.")
            return
        except Exception as e:
            QMessageBox.critical(self, APP, f"Lỗi khi xuất file:\n{e}")
            return
        if QMessageBox.question(self, APP, "Đã xuất xong. Mở file ngay?") == QMessageBox.Yes:
            _open_file(path)

    def _yr(self):
        return (self.p.get("year") or "").replace(" ", "")

    def export_school(self):
        self._do_export(lambda f: excel.export_school(self.p, self.p["result"]["lessons"], f), f"TKB_toan_truong_{self._yr()}.xlsx")

    def export_pccm(self):
        if not self.p["assign"]:
            QMessageBox.information(self, APP, "Chưa có phân công. Hãy làm Bước 3.")
            return
        self._do_export(lambda f: excel.export_pccm(self.p, f), f"PCCM_{self._yr()}.xlsx", need_tkb=False)

    def export_all_teachers(self):
        self._do_export(lambda f: excel.export_all_teachers(self.p, self.p["result"]["lessons"], f), f"TKB_giao_vien_{self._yr()}.xlsx")

    def export_teacher(self, name):
        self._do_export(lambda f: excel.export_teacher(self.p, self.p["result"]["lessons"], name, f), f"TKB_{name}.xlsx")

    def export_class(self, c):
        self._do_export(lambda f: excel.export_class(self.p, self.p["result"]["lessons"], c, f), f"TKB_lop_{c.replace('/', '-')}.xlsx")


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
    app.setApplicationName(APP)
    apply_theme(app)
    w = MainWindow()
    w.show()
    busy = [False]

    def on_crash(et, ev, tb):
        """Lỗi ngoài ý muốn: ghi nhật ký, cất ngay một bản công việc, báo cho người dùng thay vì im lặng."""
        txt = "".join(traceback.format_exception(et, ev, tb))
        sys.__stderr__ and sys.__stderr__.write(txt)
        if busy[0]:
            return
        busy[0] = True
        try:
            DOCS.mkdir(parents=True, exist_ok=True)
            with open(DOCS / "loi.log", "a", encoding="utf-8") as f:
                f.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')}\n{txt}")
            w.backup_current("khan_cap")
            QMessageBox.critical(w, APP, "Phần mềm vừa gặp một lỗi ngoài ý muốn.\nCông việc của bạn đã được cất một bản "
                                         "(Tệp → Khôi phục bản sao lưu…). Bạn có thể làm tiếp; nếu thấy bất thường hãy "
                                         "đóng rồi mở lại phần mềm.\n\n" + txt[-500:])
        except Exception:
            pass
        finally:
            busy[0] = False
    sys.excepthook = on_crash

    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        w.open_path(sys.argv[1])
    elif AUTOSAVE.exists():
        try:
            model.load(str(AUTOSAVE))
            ok = True
        except Exception:
            ok = False
        if not ok:                                  # file tự lưu hỏng: cất sang một bên, mời mở bản sao lưu gần nhất
            backup_file(AUTOSAVE, "hong")
            AUTOSAVE.unlink()
            if list_backups() and QMessageBox.question(
                    w, APP, "File tự lưu lần trước bị hỏng, không mở được.\nMở bản sao lưu gần nhất "
                            f"({list_backups()[0][1]})?") == QMessageBox.Yes:
                w.open_path(str(list_backups()[0][0]), as_copy=True)
        elif QMessageBox.question(w, APP, "Tiếp tục công việc lần trước?") == QMessageBox.Yes:
            w.open_path(str(AUTOSAVE))
        else:
            backup_file(AUTOSAVE, "lan_truoc")     # không tiếp tục nhưng vẫn giữ lại, phòng khi cần
    sys.exit(app.exec())
