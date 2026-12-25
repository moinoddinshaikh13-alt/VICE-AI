@echo off
setlocal
cd /d "%~dp0"
echo.
echo VICE Browser Agent uses your existing Chrome or Edge profile.
echo This setup does NOT install Playwright or a separate Chromium browser.
echo.
echo 1. Open chrome://extensions in Chrome, or edge://extensions in Edge.
echo 2. Enable Developer mode.
echo 3. Choose Load unpacked and select:
echo    %CD%\browser-extension
echo 4. In VICE, open Skills -^> Browser Automation and copy the setup token.
echo 5. Open the extension options, paste the token, enable the connection,
echo    save, and approve the optional website-access permission.
echo.
echo Install the extension in only one browser profile at a time.
echo See browser-extension\README.md for troubleshooting.
echo.
start "" explorer.exe "%CD%\browser-extension"
pause
endlocal
