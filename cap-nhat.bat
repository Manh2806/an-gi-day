@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
python dong-bo.py && (echo Xong. Mo lai app sau khoang 5 phut.) || (echo CO LOI, xem dong-bo.log)
pause
