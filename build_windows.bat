@echo off
REM Dong goi file exe tren Windows: dist\XepTKB.exe
python -m pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --name XepTKB --collect-all ortools --collect-all numpy main.py
pause
