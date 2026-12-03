; Inno Setup script for the Windows installer.  Run from the project folder after PyInstaller:
;     iscc /DAppVersion=1.0.0 installer\windows.iss
; Result: dist\TwentyQuestions-Setup-<version>.exe
;
; Installs for the current user only (no admin prompt) into %LOCALAPPDATA%\Programs\TwentyQuestions.
; The player's data (settings.json with their key, the database) lives in %APPDATA%\TwentyQuestions and is kept on
; update.  Uninstalling asks "Also remove my data?" with No as the default.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6F3B2C4E-7A1D-4E8B-9C55-2D0A7E1F4B93}
AppName=Twenty Questions
AppVersion={#AppVersion}
AppPublisher=Twenty Questions
DefaultDirName={localappdata}\Programs\TwentyQuestions
DefaultGroupName=Twenty Questions
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=TwentyQuestions-Setup-{#AppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\TwentyQuestions.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\TwentyQuestions\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Twenty Questions"; Filename: "{app}\TwentyQuestions.exe"
Name: "{group}\Uninstall Twenty Questions"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Twenty Questions"; Filename: "{app}\TwentyQuestions.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\TwentyQuestions.exe"; Description: "Play Twenty Questions now"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
  begin
    DataDir := ExpandConstant('{userappdata}\TwentyQuestions');
    if DirExists(DataDir) then
      if MsgBox('Also remove my data?' + #13#10 + #13#10 +
                'This deletes your accounts, games, leaderboard and your saved OpenAI key (' + DataDir + ').',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
