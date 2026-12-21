; Instalador do Monitor de Rede (Inno Setup 6). Gerado pelo build.bat.
#define AppName "Monitor de Rede"
#define AppVersion "0.1.0"

[Setup]
AppId={{8F3C2A51-7B4E-4C1D-9E2A-6D5B3F1A0C77}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\MonitorRede
DefaultGroupName={#AppName}
OutputDir=..\dist
OutputBaseFilename=MonitorRede-Setup-{#AppVersion}
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\MonitorRede.exe
DisableProgramGroupPage=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "firewall"; Description: "Liberar a porta 8000 no Firewall do Windows (acesso de outros computadores da rede)"
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"

[Dirs]
Name: "{commonappdata}\MonitorRede"

[Files]
Source: "..\dist\MonitorRede\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "install-task.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "uninstall-task.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "config.ini"; DestDir: "{commonappdata}\MonitorRede"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\exemplo_dispositivos.csv"; DestDir: "{app}"; Flags: ignoreversion

[INI]
Filename: "{app}\Abrir Monitor.url"; Section: "InternetShortcut"; Key: "URL"; String: "http://localhost:8000"

[Icons]
Name: "{group}\Abrir Monitor de Rede"; Filename: "{app}\Abrir Monitor.url"
Name: "{group}\Pasta de dados, configuração e log"; Filename: "{commonappdata}\MonitorRede"
Name: "{group}\Desinstalar"; Filename: "{uninstallexe}"
Name: "{commondesktop}\Monitor de Rede"; Filename: "{app}\Abrir Monitor.url"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\install-task.ps1"" -ExePath ""{app}\MonitorRede.exe"" -Firewall"; Flags: runhidden waituntilterminated; StatusMsg: "Configurando inicialização automática..."; Tasks: firewall
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\install-task.ps1"" -ExePath ""{app}\MonitorRede.exe"""; Flags: runhidden waituntilterminated; StatusMsg: "Configurando inicialização automática..."; Tasks: not firewall
Filename: "{app}\Abrir Monitor.url"; Description: "Abrir o Monitor de Rede"; Flags: postinstall shellexec nowait skipifsilent

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\uninstall-task.ps1"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveTask"

[UninstallDelete]
Type: files; Name: "{app}\Abrir Monitor.url"

[Code]
// Para a versão em execução antes de copiar os arquivos (necessário em atualizações).
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Exec(ExpandConstant('{sys}\schtasks.exe'), '/End /TN MonitorRede', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM MonitorRede.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := '';
end;
