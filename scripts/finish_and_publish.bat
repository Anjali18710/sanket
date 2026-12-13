@echo off
REM Plain words: rebuilds the analysis, loads the database, checks the website builds,
REM then saves everything to GitHub. A log of every step goes to logs\finish_and_publish.log
cd /d "%~dp0.."
set LOG=logs\finish_and_publish.log
echo ==== %date% %time% ==== > %LOG%

echo [1/3] Analysis + database load ... >> %LOG%
.venv\Scripts\python pipeline\run_all.py --offline >> %LOG% 2>&1
if errorlevel 1 ( echo STOPPED at step 1 - see log >> %LOG% & goto :end )

echo [2/3] Website install + build ... >> %LOG%
pushd web
call npm install --no-audit --no-fund >> ..\%LOG% 2>&1
if errorlevel 1 ( popd & echo STOPPED at npm install >> %LOG% & goto :end )
call npm run build >> ..\%LOG% 2>&1
if errorlevel 1 ( popd & echo STOPPED at npm run build >> %LOG% & goto :end )
popd

echo [3/3] Save to GitHub ... >> %LOG%
git add -A >> %LOG% 2>&1
git commit -m "Analysis, database, Excel model and website" >> %LOG% 2>&1
git push >> %LOG% 2>&1
if errorlevel 1 ( echo STOPPED at git push >> %LOG% & goto :end )
echo ALL DONE >> %LOG%

:end
echo Finished. Details are in %LOG%
timeout /t 8
