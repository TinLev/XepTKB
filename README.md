# Xếp TKB Giáo viên (THCS)

Phần mềm xếp thời khóa biểu cho giáo viên, chạy offline, xuất Excel.

## Dùng trên Windows
1. Giải nén file zip, nhấp đúp `XepTKB.exe`.
2. Lần đầu Windows có thể báo "Windows protected your PC": bấm **More info** → **Run anyway**.
3. Muốn dùng thử: menu **Tệp → Mở dữ liệu mẫu**, vào tab **5. Xếp lịch**, bấm **Xếp thời khóa biểu**.

## Các bước (cột bên trái phần mềm)
1. **Đưa file vào**: kéo file giáo viên chủ nhiệm (Word/Excel) và file PCCM kỳ trước (Excel) vào.
2. **Giáo viên**: tick *Nhà xa* hoặc *Con nhỏ* cho người cần ưu tiên. Còn lại phần mềm tự tối ưu.
3. **Phân công**: bấm *Chia phân công* (có thể sửa tay), xuất được PCCM mới.
4. **Quy định trường**: đã điền sẵn, thường không cần sửa.
5. **Xếp TKB**: bấm nút lớn, chờ khoảng 3 phút.
6. **Xem và xuất**: bấm tên giáo viên/lớp để xem TKB, bấm 1 tiết rồi bấm ô xanh để đổi chỗ (Ctrl+Z hoàn tác).
   Nút xuất: *TKB toàn trường*, *PCCM*, *TKB tất cả giáo viên*, và *xuất file riêng* cho từng người.

Công việc tự lưu vào thư mục Documents/XepTKB.

## Dành cho người phát triển
- Chạy trên Mac: `.venv/bin/python main.py`
- Đóng gói Mac: `./build_mac.sh` → `dist/XepTKB.app`
- File `.exe` được GitHub Actions tự đóng gói mỗi lần đẩy code lên nhánh `main` (xem tab Actions → bản build mới nhất → Artifacts).
