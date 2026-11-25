# Xếp TKB Giáo viên (THCS)

Phần mềm xếp thời khóa biểu cho giáo viên, chạy offline, xuất Excel.

## Dùng trên Windows
1. Giải nén file zip, nhấp đúp `XepTKB.exe`.
2. Lần đầu Windows có thể báo "Windows protected your PC": bấm **More info** → **Run anyway**.

## Các bước (cột bên trái phần mềm)
1. **Đưa file vào**: kéo file giáo viên chủ nhiệm (Word/Excel) và file PCCM kỳ trước (Excel) vào.
2. **Giáo viên**: tick *Nhà xa* hoặc *Con nhỏ* cho người cần ưu tiên. Còn lại phần mềm tự tối ưu.
3. **Phân công**: bấm *Chia phân công* (có thể sửa tay), xuất được PCCM mới.
4. **Quy định trường**: đã điền sẵn, thường không cần sửa.
5. **Xếp TKB**: bấm nút lớn, chờ tối đa 3 phút. Màn hình báo khi đã có TKB dùng được; phần mềm tự dừng sớm
   khi kết quả không còn cải thiện, hoặc bấm *Dừng và lấy kết quả* bất cứ lúc nào.
6. **Xem và xuất**: bấm tên giáo viên/lớp để xem TKB, bấm 1 tiết rồi bấm ô xanh để đổi chỗ (Ctrl+Z hoàn tác).
   Tiết đã chỉnh tay được ghim 📌 (chuột phải vào tiết để ghim/bỏ ghim). Bấm *Tối ưu lại (giữ tiết đã ghim)* để
   phần mềm giữ nguyên các tiết ghim và xếp lại phần còn lại cho hợp lý; không ưng thì *Hoàn tác*.
   Nút xuất: *TKB toàn trường*, *PCCM*, *TKB tất cả giáo viên*, và *xuất file riêng* cho từng người.

Công việc tự lưu vào thư mục Documents/XepTKB. Mỗi lần mở file khác, làm dự án mới hoặc đưa file mới vào,
bản đang làm được cất vào Documents/XepTKB/sao_luu (giữ 20 bản gần nhất; menu *Tệp → Mở thư mục sao lưu*).

## Dành cho người phát triển
- Chạy trên Mac: `.venv/bin/python main.py`
- Kiểm thử: `.venv/bin/python -m unittest discover -s tests` (khoảng 40 giây)
- Đóng gói Mac: `./build_mac.sh` → `dist/XepTKB.app`
- File `.exe` được GitHub Actions tự đóng gói mỗi lần đẩy code lên nhánh `main` (xem tab Actions → bản build mới nhất → Artifacts).
