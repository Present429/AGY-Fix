; AGY Fix Installer Script (Inno Setup 7)
; Build: ISCC.exe /DMyAppVersion=1.0.0 AGYFix.iss

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#define MyAppName "AGY Fix"
#define MyAppExeName "AGY Fix.exe"
#define MyAppPublisher "AGY Fix (GPL-3.0)"
#define MyAppId "{{B6C1E0F4-2A7D-4D0B-9C1E-7A9F1B2C3D4E}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion=1.0.0.0
VersionInfoTextVersion=1.0.0
VersionInfoProductVersion=1.0.0
VersionInfoProductTextVersion=1.0.0
VersionInfoCompany=AGY Fix
VersionInfoDescription=AGY Fix Setup - Antigravity / agy Repair Tool
VersionInfoProductName=AGY Fix
VersionInfoCopyright=GPL-3.0
DefaultDirName={autopf}\{#MyAppName}
AppendDefaultDirName=yes
DisableDirPage=no
DirExistsWarning=auto
UsePreviousAppDir=yes
DefaultGroupName=AGY Fix
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=AGYFix-Setup-{#MyAppVersion}
SetupIconFile=..\assets\agyfix.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
WizardStyle=modern
WizardImageFile=images\wizard_large_100.png,images\wizard_large_125.png,images\wizard_large_150.png,images\wizard_large_175.png,images\wizard_large_200.png,images\wizard_large_250.png
WizardSmallImageFile=images\wizard_small_100.png,images\wizard_small_125.png,images\wizard_small_150.png,images\wizard_small_175.png,images\wizard_small_200.png,images\wizard_small_250.png
WizardImageStretch=yes
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ShowLanguageDialog=yes
UsePreviousLanguage=no
LicenseFile=disclaimer_zh.txt
DisableWelcomePage=no
AllowNoIcons=yes
SetupLogging=yes
CloseApplications=no
RestartApplications=no
ChangesAssociations=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
chinesesimplified.WelcomeLabel1=欢迎安装 AGY Fix
chinesesimplified.WelcomeLabel2=本程序将在你的电脑上安装 AGY Fix v{#MyAppVersion}。%n%nAGY Fix 是一个本地修复工具，可识别并修复 Antigravity 主程序、CLI、IDE 与 VS Code 扩展的授权门禁，支持一键修复与备份还原。%n%n界面支持简体中文与 English：可在安装时选择语言，也可在安装完成后通过应用内“设置”随时切换。%n%n本软件与 Google 无任何关系，仅作学习交流；会修改程序底层文件，风险自担（详见下一页免责声明）。
english.WelcomeLabel1=Welcome to AGY Fix Setup
english.WelcomeLabel2=This wizard will install AGY Fix v{#MyAppVersion} on your computer.%n%nAGY Fix is a local repair tool that detects and fixes authorization gates in the Antigravity Manager, CLI, IDE and VS Code extension, with one-click fixing and backup restore.%n%nThe interface supports Simplified Chinese and English: choose a language here during setup, or switch anytime later in the app's Settings.%n%nThis software is not affiliated with Google and is for study and exchange only; it modifies underlying program files at your own risk (see the disclaimer on the next page).
chinesesimplified.FinishedHeadingLabel=AGY Fix 安装完成
chinesesimplified.FinishedLabel=AGY Fix 已成功安装到你的电脑。%n%n界面语言已按你安装时的选择保存，之后可在应用内“设置”中随时切换。%n%n使用前请先阅读并同意免责声明；与 Google 无任何关系，修改底层文件风险自担。
english.FinishedHeadingLabel=AGY Fix has been installed
english.FinishedLabel=AGY Fix has been successfully installed on your computer.%n%nYour interface language choice has been saved and can be changed anytime in the app's Settings.%n%nPlease read and accept the disclaimer before use; not affiliated with Google, and modifying underlying files is at your own risk.
chinesesimplified.ConfirmUninstall=确定要卸载 AGY Fix 吗？%n%n应用配置与已生成的 .agybak 备份不会被删除。
english.ConfirmUninstall=Are you sure you want to uninstall AGY Fix?%n%nApp configuration and existing .agybak backups will not be removed.

[CustomMessages]
chinesesimplified.LaunchAppDesc=启动 AGY Fix
english.LaunchAppDesc=Launch AGY Fix
chinesesimplified.DirAutoSubHint=提示：若所选目录的末级文件夹名不是 "{#MyAppName}"，安装时将自动在该目录下创建 "{#MyAppName}" 子文件夹。
english.DirAutoSubHint=Note: If the selected folder is not named "{#MyAppName}", a "{#MyAppName}" subfolder will be created automatically.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\build\AGYFixApp\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\DISCLAIMER.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\DISCLAIMER_EN.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "disclaimer_zh.txt"; DestDir: "{tmp}"; Flags: dontcopy
Source: "disclaimer_en.txt"; DestDir: "{tmp}"; Flags: dontcopy

[Icons]
Name: "{group}\AGY Fix"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AGY Fix"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\AGYFix"; Flags: uninsdeletekey

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchAppDesc}"; Flags: nowait postinstall skipifsilent

[Code]
var
  SelectedLangCode: String;
  DirAutoSubHintLabel: TNewStaticText;

function EnsureAppSubfolder(const RawDir: String): String;
var
  Clean, Leaf: String;
begin
  Clean := Trim(RawDir);
  if Clean = '' then
  begin
    Result := ExpandConstant('{autopf}\{#MyAppName}');
    Exit;
  end;
  StringChangeEx(Clean, '/', '\', True);
  while (Length(Clean) > 3) and (Clean[Length(Clean)] = '\') do
    Delete(Clean, Length(Clean), 1);
  if (Length(Clean) = 2) and (Clean[2] = ':') then
    Clean := Clean + '\';
  if (Length(Clean) = 3) and (Clean[2] = ':') and (Clean[3] = '\') then
  begin
    Result := Clean + '{#MyAppName}';
    Exit;
  end;
  Leaf := ExtractFileName(Clean);
  if CompareText(Leaf, '{#MyAppName}') = 0 then
    Result := Clean
  else
    Result := AddBackslash(Clean) + '{#MyAppName}';
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = wpSelectDir then
    WizardForm.DirEdit.Text := EnsureAppSubfolder(WizardForm.DirEdit.Text);
end;

function ActiveLangCode(): String;
begin
  if ActiveLanguage = 'english' then
    Result := 'en'
  else
    Result := 'zh';
end;

{ Update "lang" inside an existing JSON object, preserving all other bytes. }
function SetJsonLang(const Data: AnsiString; const Lang: AnsiString): AnsiString;
var
  P, Q, R, E: Integer;
  S: AnsiString;
begin
  S := Data;
  P := Pos('"lang"', S);
  if P > 0 then
  begin
    Q := P + Length('"lang"');
    while (Q <= Length(S)) and (S[Q] <> ':') do
      Inc(Q);
    if Q > Length(S) then
    begin
      Result := Data;
      Exit;
    end;
    Inc(Q);
    while (Q <= Length(S)) and ((S[Q] = ' ') or (S[Q] = #9) or (S[Q] = #10) or (S[Q] = #13)) do
      Inc(Q);
    if (Q > Length(S)) or (S[Q] <> '"') then
    begin
      Result := Data;
      Exit;
    end;
    R := Q + 1;
    while (R <= Length(S)) and (S[R] <> '"') do
      Inc(R);
    if R > Length(S) then
    begin
      Result := Data;
      Exit;
    end;
    Result := Copy(S, 1, Q) + Lang + Copy(S, R, Length(S) - R + 1);
    Exit;
  end;

  { No lang key: insert it before the final closing brace. }
  R := Length(S);
  while (R > 0) and (S[R] <> '}') do
    Dec(R);
  if R = 0 then
  begin
    Result := Data;
    Exit;
  end;
  E := Pos('"', Copy(S, 1, R - 1));
  if E > 0 then
    Result := Copy(S, 1, R - 1) + ', "lang": "' + Lang + '"' + Copy(S, R, Length(S) - R + 1)
  else
    Result := Copy(S, 1, R - 1) + '"lang": "' + Lang + '"' + Copy(S, R, Length(S) - R + 1);
end;

procedure ApplySelectedLanguage();
var
  CfgDir, CfgFile, Lang: String;
  S, NewS: AnsiString;
  LangA: AnsiString;
begin
  Lang := ActiveLangCode();
  RegWriteStringValue(HKCU, 'Software\AGYFix', 'Language', Lang);

  LangA := Lang;
  CfgDir := ExpandConstant('{userappdata}\.agyfix');
  ForceDirectories(CfgDir);
  CfgFile := CfgDir + '\config.json';
  if FileExists(CfgFile) then
  begin
    if not LoadStringFromFile(CfgFile, S) then
      Exit;
    NewS := SetJsonLang(S, LangA);
    SaveStringToFile(CfgFile, NewS, False);
  end
  else
  begin
    NewS := '{' + #13#10 + '  "lang": "' + LangA + '"' + #13#10 + '}' + #13#10;
    SaveStringToFile(CfgFile, NewS, False);
  end;
end;

procedure InitializeWizard();
var
  S: AnsiString;
  F: String;
begin
  if ActiveLanguage = 'english' then
    F := 'disclaimer_en.txt'
  else
    F := 'disclaimer_zh.txt';
  ExtractTemporaryFile(F);
  if LoadStringFromFile(ExpandConstant('{tmp}\' + F), S) then
    WizardForm.LicenseMemo.Lines.Text := UTF8Decode(S);

  DirAutoSubHintLabel := TNewStaticText.Create(WizardForm.SelectDirPage);
  DirAutoSubHintLabel.Parent := WizardForm.SelectDirPage;
  DirAutoSubHintLabel.Left := WizardForm.DirEdit.Left;
  DirAutoSubHintLabel.Top := WizardForm.DirEdit.Top + WizardForm.DirEdit.Height + ScaleY(8);
  DirAutoSubHintLabel.Width := (WizardForm.DirBrowseButton.Left + WizardForm.DirBrowseButton.Width) - WizardForm.DirEdit.Left;
  DirAutoSubHintLabel.WordWrap := True;
  DirAutoSubHintLabel.AutoSize := True;
  DirAutoSubHintLabel.Font.Color := $008B7464;
  DirAutoSubHintLabel.Caption := CustomMessage('DirAutoSubHint');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    SelectedLangCode := ActiveLangCode();
    ApplySelectedLanguage();
  end;
end;
