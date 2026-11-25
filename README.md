# Xếp TKB Giáo viên (THCS)

Phần mềm xếp thời khóa biểu cho giáo viên, chạy offline, xuất Excel.

## Dùng trên Windows
1. Giải nén file zip, nhấp đúp `XepTKB.exe`.
2. Lần đầu Windows có thể báo "Windows protected your PC": bấm **More info** → **Run anyway**.
3. Muốn dùng thử: menu **Tệp → Mở dữ liệu mẫu**, vào tab **5. Xếp lịch**, bấm **Xếp thời khóa biểu**.

## Các bước
1. **Trường & lớp**: số lớp mỗi khối, khối học sáng/chiều, tiết cố định (chào cờ, sinh hoạt).
2. **Môn học**: số tiết/tuần, môn học trái buổi, quy định Văn (1 lần 2 tiết liền/tuần), Toán (2 tiết/buổi phải cách nhau).
3. **Giáo viên & nguyện vọng**: chủ nhiệm, nguyện vọng, lịch bận. Có thể nhập từ file Excel mẫu.
4. **Phân công**: ai dạy môn gì, lớp nào.
5. **Xếp lịch**: sắp thứ tự ưu tiên nguyện vọng rồi bấm Xếp.
6. **Kết quả**: xem theo GV/lớp, đổi chỗ tiết, xuất Excel.

Lưu dự án (Ctrl+S) thành file `.tkb` để dùng lại.

## Dành cho người phát triển
- Chạy trên Mac: `.venv/bin/python main.py`
- Đóng gói Mac: `./build_mac.sh` → `dist/XepTKB.app`
- File `.exe` được GitHub Actions tự đóng gói mỗi lần đẩy code lên nhánh `main` (xem tab Actions → bản build mới nhất → Artifacts).
