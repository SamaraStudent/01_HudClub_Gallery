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

echo Настройка пользователя...
git config user.name "%git_user%"
git config user.email "%git_email%"

echo Настройка удалённого репозитория...
git remote remove origin >nul 2>&1
git remote add origin "%repo_url%"

echo Создание orphan-ветки...
git branch -D %temp_branch% >nul 2>&1
git checkout --orphan %temp_branch%

echo Добавление файлов...
git add -A

echo Создание коммита...
git commit -m "Публикация галереи" >nul
if %errorlevel% neq 0 goto :no_commit

echo Замена основной ветки...
git branch -D %branch% >nul 2>&1
git branch -m %branch%

echo Отправка на GitHub (может занять несколько минут)...
git push --progress -f origin %branch%
if %errorlevel% neq 0 goto :no_push

echo Перезапуск деплоя на GitHub Pages...
git commit --allow-empty -m "Trigger redeploy" >nul
git push --progress origin %branch% >nul

echo ========================================
echo Готово! Сайт опубликован.
echo https://samarastudent.github.io/HudClubRazveska/
echo ========================================
if not "%PUBLISH_NO_PAUSE%"=="1" pause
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

:no_commit
echo [ОШИБКА] Не удалось создать коммит
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 1

:no_push
echo [ОШИБКА] Не удалось отправить на GitHub.
echo Если появится окно авторизации — войдите под аккаунтом SamaraStudent.
if not "%PUBLISH_NO_PAUSE%"=="1" pause
exit /b 1