@echo off
:: -------------------------------------------------
::  AIR Mouse — Double-click launcher
:: -------------------------------------------------
pushd "D:\AIR mouse"
call .venv\Scripts\activate.bat
python -m air_mouse
popd
