@echo off
set /p email="Enter your GitHub Email: "
set /p name="Enter your GitHub Username: "

echo Setting up git config...
git config --local user.email "%email%"
git config --local user.name "%name%"

echo.
echo Git identity configured locally for this project.
echo Now you can commit and push.
pause
