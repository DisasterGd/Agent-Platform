; Proteus 安装包脚本（v0.9.6，Inno Setup 6）
; 构建（仓库根目录）：.venv\Scripts\python.exe scripts\build_installer.py
; 设计决定：
;   per-user 安装（%LOCALAPPDATA%\Programs\Proteus，全程无 UAC——未签名下蓝窗越少越好）；
;   安装内容 = 同一个 dist\Proteus.exe（单一事实来源，不重复打包）；
;   运行期数据（.env 与 data/）按既有逻辑落在 exe 旁 = 安装目录内，目录可写、逻辑零改动；
;   卸载只删程序本体，.env 与 data/ 用户数据默认保留（卸载完成有提示）。

#define MyAppName "Proteus"
#define MyAppURL "https://github.com/DisasterGd/Agent-Platform"

[Setup]
AppId={{6F3A9E21-4C7B-4D58-8A2E-1B9D7C45F3A0}
AppName={#MyAppName}
AppVersion={#APP_VERSION}
AppPublisher={#MyAppName}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\Proteus.exe
SetupIconFile=..\assets\brand\proteus.ico
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=Proteus-Setup-{#APP_VERSION}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no

[Languages]
Name: "chinese"; MessagesFile: "compiler:Default.isl,ChineseOverride.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Proteus.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\Proteus.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\Proteus.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\Proteus.exe"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[Code]
// 卸载完成提示：用户数据（.env 与 data/）保留在安装目录，需彻底删除请手动清理。
// 静默卸载（UninstallSilent）不弹框，保证自动化测试与无人值守卸载不被阻塞。
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if not UninstallSilent then
      MsgBox('你的对话数据与配置已保留在安装目录（.env 与 data 文件夹）。' + #13#10 +
             '需要彻底删除请手动清理该目录。', mbInformation, MB_OK);
end;
