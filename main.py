import sys


def _say(*a):
    """In an toàn: bản đóng gói windowed có sys.stdout = None."""
    try:
        if sys.stdout:
            print(*a, flush=True)
    except Exception:
        pass


def selftest(out):
    """Kiểm tra nhanh bản đóng gói: xếp dữ liệu mẫu rồi xuất Excel."""
    from tkb import excel, model, solver
    p = model.sample_project()
    p["time_limit"] = 20
    r = solver.solve(p)
    _say("status", r["status"], "lessons", len(r["lessons"]))
    if not r["lessons"]:
        _say("selftest FAILED: không xếp được")
        sys.exit(1)
    excel.export(p, r["lessons"], out)
    _say("ok", out)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        selftest(sys.argv[2])
    else:
        from tkb.gui import main
        main()
