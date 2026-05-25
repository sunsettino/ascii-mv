@echo off
cd /d "%~dp0"
title ASCII MV Player - Build

python --version
python -m pip install --quiet --upgrade pip setuptools wheel
pip install --quiet --upgrade spotipy opencv-python numpy colorama yt-dlp pyinstaller pygame-ce

pyinstaller --onefile --console --name ascii_mv --hidden-import spotipy --hidden-import spotipy.oauth2 --hidden-import cv2 --hidden-import pygame --hidden-import pygame.mixer --hidden-import colorama --hidden-import numpy --collect-submodules yt_dlp --collect-submodules spotipy ascii_mv.py

if %ERRORLEVEL% NEQ 0 (
    echo Build failed.
    pause & exit /b 1
)

echo.
echo Build complete. Exe: dist\ascii_mv.exe
echo Put ffmpeg.exe next to the exe for audio sync support.
echo Download ffmpeg: https://ffmpeg.org/download.html
echo.
pause
