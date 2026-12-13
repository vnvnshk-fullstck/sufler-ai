@echo off
rem Запуск без консоли: открывает окно загрузки / приложение
cd /d "%~dp0"
where pyw >nul 2>&1 && (start "" pyw -3 "SuflerAI.pyw" & exit /b)
where pythonw >nul 2>&1 && (start "" pythonw "SuflerAI.pyw" & exit /b)
echo Python не найден. Установите его с https://www.python.org/downloads/ (отметьте "Add Python to PATH").
pause
