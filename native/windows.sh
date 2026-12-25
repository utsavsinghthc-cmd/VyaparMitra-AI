set -eu
curl -fsSL https://github.com/electron/electron/releases/download/v42.0.0/electron-v42.0.0-win32-x64.zip -o electron.zip
echo "2707fbf25e0e18211a00f90b97e0fb2a00cf10a17ef0fa9d873e177e1d3286bc  electron.zip" | sha256sum -c
unzip -qo electron.zip -d win
mv win/electron.exe "win/VyaparMitra AI.exe"
rm -f win/resources/default_app.asar
mkdir -p win/resources/app
cp main.js package.json icon.ico win/resources/app/
makensis setup.nsi
