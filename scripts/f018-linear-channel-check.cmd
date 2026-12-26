@echo off
setlocal
set /a a=1,b=2,x=1,eps=(a+b)*x,x8=8*x,ratio=(a+b)*x8/eps
echo F018 a=%a% b=%b% x=%x% epsilon=%eps% x8=%x8% ratio=%ratio%
if not "%ratio%"=="8" exit /b 1
exit /b 0
