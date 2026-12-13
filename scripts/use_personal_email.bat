@echo off
REM Plain words: makes this project's commits use your personal email, rewrites the
REM existing commits to show it too, and updates GitHub. Log: logs\use_personal_email.log
cd /d "%~dp0.."
set LOG=logs\use_personal_email.log
echo ==== %date% %time% ==== > %LOG%
git config user.name "Anjali" >> %LOG% 2>&1
git config user.email "anjali.18710@gmail.com" >> %LOG% 2>&1
git add -A >> %LOG% 2>&1
git commit -m "Add helper script for commit email" >> %LOG% 2>&1
git rebase -r --root --exec "git commit --amend --no-edit --reset-author" >> %LOG% 2>&1
if errorlevel 1 ( echo STOPPED at rebase >> %LOG% & git rebase --abort >> %LOG% 2>&1 & goto :end )
git log --format="%%h %%an <%%ae> %%s" >> %LOG% 2>&1
git push --force-with-lease >> %LOG% 2>&1
if errorlevel 1 ( echo STOPPED at push >> %LOG% & goto :end )
echo ALL DONE >> %LOG%
:end
echo Finished. Details are in %LOG%
timeout /t 8
