#!/bin/bash
# Đóng gói ứng dụng Mac (để kiểm tra): dist/XepTKB.app
cd "$(dirname "$0")"
.venv/bin/pyinstaller --noconfirm --clean --windowed --name XepTKB \
  --collect-all ortools --collect-all numpy main.py
