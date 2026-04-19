@echo off
REM One-click GitHub publisher.
REM Initialiseert git, commit, maakt een nieuwe public repo en pusht.
REM Vereist: git + GitHub CLI (gh). Authenticeer eenmalig via `gh auth login`.

setlocal
cd /d "%~dp0"

set "REPO_NAME=reminders-demo"
set "VISIBILITY=--public"
set "DESCRIPTION=Flask demo voor persoonlijke herinneringen, met DevSecOps defaults (CSRF, CSP, pbkdf2, IDOR-tests, CI)."

echo === GitHub publisher ===
echo Repo:       %REPO_NAME%
echo Visibility: %VISIBILITY%
echo.

REM --- Check prerequisites ---------------------------------------------------
where git >nul 2>nul
if errorlevel 1 (
    echo [FOUT] git niet gevonden. Installeer Git for Windows: https://git-scm.com/download/win
    pause
    exit /b 1
)

where gh >nul 2>nul
if errorlevel 1 (
    echo [FOUT] GitHub CLI ^(gh^) niet gevonden.
    echo Installeer via: winget install --id GitHub.cli
    echo Daarna: gh auth login
    pause
    exit /b 1
)

gh auth status >nul 2>nul
if errorlevel 1 (
    echo [FOUT] Je bent niet ingelogd bij GitHub CLI.
    echo Voer eerst uit: gh auth login
    pause
    exit /b 1
)

REM --- Git init (idempotent) -------------------------------------------------
if not exist ".git" (
    echo [1/4] Git repo initialiseren...
    git init -b main >nul
    if errorlevel 1 (
        echo [FOUT] git init mislukt.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Git repo bestaat al.
)

REM --- Stage + commit --------------------------------------------------------
echo [2/4] Bestanden toevoegen en committen...
git add .
git diff --cached --quiet
if errorlevel 1 (
    git commit -m "Initial commit: reminders demo met DevSecOps defaults" >nul
    if errorlevel 1 (
        echo [FOUT] git commit mislukt. Controleer je git user.email / user.name.
        echo Fix: git config --global user.email "jij@voorbeeld.nl"
        echo      git config --global user.name "Je Naam"
        pause
        exit /b 1
    )
) else (
    echo       Niets te committen ^(geen wijzigingen^).
)

REM --- Create remote repo + push --------------------------------------------
echo [3/4] GitHub-repo aanmaken en pushen...
gh repo view %REPO_NAME% >nul 2>nul
if errorlevel 1 (
    gh repo create %REPO_NAME% %VISIBILITY% --description "%DESCRIPTION%" --source=. --remote=origin --push
    if errorlevel 1 (
        echo [FOUT] gh repo create mislukt.
        pause
        exit /b 1
    )
) else (
    echo       Repo bestaat al — alleen pushen.
    git remote get-url origin >nul 2>nul
    if errorlevel 1 (
        for /f "delims=" %%u in ('gh repo view %REPO_NAME% --json sshUrl -q .sshUrl') do git remote add origin "%%u"
    )
    git push -u origin main
)

echo [4/4] Klaar.
echo.
for /f "delims=" %%u in ('gh repo view %REPO_NAME% --json url -q .url') do echo Repo URL: %%u
echo.
gh repo view %REPO_NAME% --web

endlocal
pause
