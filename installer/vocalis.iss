; Inno Setup script: wraps the PyInstaller folder dist\Vocalis into Vocalis-Setup.exe (not yet confirmed on GitHub: first run will tell).
; NOTE: Inno Setup puts comments on their own line (a ; after a value breaks the build).
; NOTE: a single Setup.exe is limited to about 2 GB. If the "natural voices" build is bigger, ship the portable zip for that build
;       (run the workflow with portable ticked) or use the lean build for the installer.
; Easiest way: double-click make_setup.bat in the project folder (it builds the app, tests it, then runs this file).
; Manual way: python build_exe.py   ->   open this file in Inno Setup -> Build
[Setup]
AppId={{8B7C1E52-4D1A-4B7E-9C55-5A0E2F7D41A3}
AppName=Vocalis
AppVersion=1.4.0
AppPublisher=Vocalis
WizardStyle=modern
DisableProgramGroupPage=yes
PrivilegesRequiredOverridesAllowed=dialog
PrivilegesRequired=lowest
DefaultDirName={autopf}\Vocalis
DefaultGroupName=Vocalis
OutputDir=Output
OutputBaseFilename=Vocalis-Setup
SetupIconFile=..\assets\vocalis.ico
UninstallDisplayIcon={app}\Vocalis.exe
Compression=lzma2/fast
; Not solid: solid LZMA of a multi-GB folder needs a lot of RAM and can run out on the build machine.
SolidCompression=no
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\dist\Vocalis\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

[Dirs]
; Voices downloaded after install are stored here, so users must be able to write to it.
Name: "{app}\models"; Check: not IsAdminInstallMode
Name: "{app}\models"; Permissions: users-modify; Check: IsAdminInstallMode

[UninstallDelete]
Type: filesandordirs; Name: "{app}\models"

[Icons]
Name: "{group}\Vocalis"; Filename: "{app}\Vocalis.exe"
Name: "{autodesktop}\Vocalis"; Filename: "{app}\Vocalis.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"; Flags: checkedonce

[Run]
Filename: "{app}\Vocalis.exe"; Description: "Start Vocalis"; Flags: nowait postinstall skipifsilent
