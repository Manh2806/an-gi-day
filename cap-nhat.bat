@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
python export.py || goto loi
git add app/data.json
git diff --cached --quiet && (echo Khong co gi moi. & pause & exit /b)
git commit -m "Cap nhat danh sach quan" || goto loi
git push || goto loi
echo Xong. Mo lai app sau khoang 5 phut de thay du lieu moi.
pause
exit /b
:loi
echo CO LOI, chua cap nhat duoc.
pause
