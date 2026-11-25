import sys


def selftest(out):
    """Kiểm tra nhanh bản đóng gói: xếp dữ liệu mẫu rồi xuất Excel."""
    from tkb import excel, model, solver
    p = model.sample_project()
    p["time_limit"] = 15
    r = solver.solve(p)
    print("status", r["status"], "lessons", len(r["lessons"]))
    if not r["lessons"]:
        sys.exit(1)
    excel.export(p, r["lessons"], out)
    print("ok", out)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        selftest(sys.argv[2])
    else:
        from tkb.gui import main
        main()
