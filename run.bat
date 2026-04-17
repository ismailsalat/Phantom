@echo off
echo Installing dependencies...
pip install -r requirements.txt
echo.
echo Launching HumanTyper...
python main.py
pause