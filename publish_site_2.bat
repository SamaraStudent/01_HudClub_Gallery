@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ========================================
echo   Публикация HudClub Gallery на GitHub
echo ========================================

set "target_dir=D:\PRJ_Python\01_HudClub_Gallery\Gallery_Web"
set "repo_url=https://SamaraStudent@github.com/SamaraStudent/HudClubRazveska.git"
set "git_user=SamaraStudent"
set "git_email=student2yus@gmail.com"
set "branch=main"
set "temp_branch=temp_publish"

:: Максимальный размер одной порции отправки в байтах (~80 МБ)
set "max_chunk_bytes=80000000"

if not exist "%target_dir%" goto :no_dir
if not exist "%target_dir%\index.html" goto :no_index

cd /d "%target_dir%"

:: Удаляем старый .git (может быть битым или от другого репозитория)
if exist ".git" (
    echo Удаление старого .git...
    rmdir /s /q ".git" >nul 2>&1
)

:: Инициализация
echo Инициализация Git...
git init

:: Страховочная проверка, что git работает с папкой сайта
for /f "delims=" %%i in ('git rev-parse --show-toplevel 2^>nul') do set "actual_repo=%%i"
set "actual_repo_norm=%actual_repo:/=\%"
set "target_dir_norm=%target_dir:/=\%"

if /i not "%actual_repo_norm%"=="%target_dir_norm%" (
    echo [ОШИБКА] Git работает не с папкой сайта!
    echo Ожидалось: %target_dir_norm%
    echo Фактически: %actual_repo_norm%
    if not "%PUBLISH_NO_PAUSE%"=="1" pause
    exit /b 1
)

echo Настройка пользователя и параметров для больших публикаций...
git config user.name "%git_user%"
git config user.email "%git_email%"
git config core.quotePath false
git config core.longpaths true
git config http.version HTTP/1.1
git config http.postBuffer 524288000
git config http.lowSpeedLimit 0
git config http.lowSpeedTime 999999
git config pack.window 0
git config pack.threads 2

echo Настройка удалённого репозитория...
git remote remove origin >nul 2>&1
git remote add origin "%repo_url%"

echo Создание orphan-ветки...
git branch -D %temp_branch% >nul 2>&1
git checkout --orphan %temp_branch%

:: Подготовка временного файла со списком файлов текущей порции
set "chunk_file=%temp%\hudclub_chunk_%RANDOM%_%RANDOM%.txt"
type nul > "!chunk_file!"

set /a chunk_bytes=0
set /a chunk_num=1

echo Сбор файлов и отправка порциями по ~80 МБ...

for /f "delims=" %%F in ('dir /b /s /a-d ^| findstr /v /i /c:"\.git\"') do (
    set "full=%%F"
    set "rel=!full:%target_dir%=!"
    if "!rel:~0,1!"=="\" set "rel=!rel:~1!"
    :: Git pathspec надёжнее принимать с прямыми слешами
    set "rel=!rel:\=/!"

    set "fsize=%%~zF"
    set /a next_bytes=chunk_bytes + fsize

    if !next_bytes! GTR %max_chunk_bytes% (
        if !chunk_bytes! GTR 0 (
            call :push_chunk
            set /a chunk_bytes=0
            set /a chunk_num+=1
            type nul > "!chunk_file!"
        )
    )

    echo "!rel!" >> "!chunk_file!"
    set /a chunk_bytes+=fsize
)

:: Отправляем остаток
if !chunk_bytes! GTR 0 (
    call :push_chunk
)

del "!chunk_file!" >nul 2>&1

echo Перезапуск деплоя на GitHub Pages...
git commit --allow-empty -m "Trigger redeploy" >nul
git push --progress origin %branch% >nul
if !errorlevel! neq 0 (
    echo [ПРЕДУПРЕЖДЕНИЕ] Не удалось выполнить перезапуск деплоя,
    echo но основная публикация уже отправлена.
)

echo ========================================
echo Готово! Сайт опубликован.
echo https://samarastudent.github.io/HudClubRazveska/
echo ========================================
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 0

:: ===== Подпрограмма отправки одной порции =====
:push_chunk
git add --pathspec-from-file="!chunk_file!"
if !errorlevel! neq 0 goto :no_add

git commit -m "Публикация галереи (часть !chunk_num!)" >nul
if !errorlevel! neq 0 goto :no_commit

if !chunk_num! equ 1 (
    git branch -D %branch% >nul 2>&1
    git branch -m %branch%
    git push --progress -f origin %branch%
) else (
    git push --progress origin %branch%
)
if !errorlevel! neq 0 goto :no_push
exit /b 0

:no_dir
echo [ОШИБКА] Папка не найдена: %target_dir%
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 1

:no_index
echo [ОШИБКА] Сайт не сгенерирован (нет index.html).
echo Сначала нажмите "Сгенерировать сайт" в редакторе.
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 1

:no_add
echo [ОШИБКА] Не удалось добавить файлы в индекс Git.
echo Проверьте версию Git (нужна 2.25+ для --pathspec-from-file).
if exist "!chunk_file!" del "!chunk_file!" >nul 2>&1
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 1

:no_commit
echo [ОШИБКА] Не удалось создать коммит
if exist "!chunk_file!" del "!chunk_file!" >nul 2>&1
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 1

:no_push
echo [ОШИБКА] Не удалось отправить на GitHub.
echo Если появится окно авторизации — войдите под аккаунтом SamaraStudent.
if exist "!chunk_file!" del "!chunk_file!" >nul 2>&1
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 1