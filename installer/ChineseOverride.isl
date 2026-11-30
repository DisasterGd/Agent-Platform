; Proteus 安装器中文覆盖（v0.9.6，随仓库提交的自写部分翻译）
; 背景：Inno Setup 官方捆绑语言不含简体中文（6.7.3 实测），第三方翻译文件来源散乱；
; 本文件只覆盖用户能看到的界面消息，未覆盖项自动回退 Default.isl 英文。
; 键名逐一对照本机 Default.isl 核对过（LicenseAccepted / ConfirmUninstall 等）。

[LangOptions]
LanguageName=简体中文
LanguageID=$0804
DialogFontName=Microsoft YaHei UI
DialogFontSize=9
TitleFontName=Microsoft YaHei UI
TitleFontSize=18
WelcomeFontName=Microsoft YaHei UI
WelcomeFontSize=12

[Messages]
SetupAppTitle=安装 - [name]
SetupWindowTitle=安装 - [name]
ButtonBack=< 上一步(&B)
ButtonNext=下一步(&N) >
ButtonInstall=安装(&I)
ButtonCancel=取消
ButtonFinish=完成(&F)
ButtonBrowse=浏览(&B)...
ClickNext=点「下一步」继续，点「取消」退出安装。
LicenseLabel3=请阅读以下许可协议。继续安装前必须接受这些条款。
LicenseAccepted=我接受协议(&A)
LicenseNotAccepted=我不接受协议(&D)
SelectDirDesc=要把 [name] 安装到哪里？
SelectDirLabel3=安装程序将把 [name] 安装到以下文件夹。
SelectDirBrowseLabel=点「下一步」继续。想换位置请点「浏览」。
DiskSpaceMBLabel=至少需要 [mb] MB 的可用磁盘空间。
InvalidPath=必须输入带盘符的完整路径，例如：%n%nC:\APP%n%n或 UNC 路径：%n%n\\server\share
SelectTasksDesc=需要哪些附加任务？
SelectTasksLabel2=选择安装 [name] 时要执行的附加任务，然后点「下一步」。
ReadyLabel1=安装程序已准备好，即将把 [name] 安装到你的电脑。
ReadyLabel2a=点「安装」开始；想回头检查或修改设置请点「上一步」。
ReadyLabel2b=点「安装」继续安装。
ReadyMemoTasks=附加任务：
InstallingLabel=正在安装 [name]，请稍候…
FinishedHeadingLabel=[name] 安装完成
FinishedLabelNoIcons=[name] 已安装到你的电脑。
FinishedLabel=[name] 已安装到你的电脑。可通过开始菜单或桌面快捷方式启动。
ExitSetupTitle=退出安装
ExitSetupMessage=安装尚未完成。现在退出的话程序不会被安装。%n%n之后随时可以重新运行安装程序。%n%n确定退出？
UninstallAppTitle=卸载
UninstallAppFullTitle=卸载 %1
ConfirmUninstall=确定要完全移除 %1 及其全部组件吗？
UninstallStatusLabel=正在从电脑移除 %1，请稍候…
UninstalledAll=%1 已从你的电脑移除。
UninstalledMost=%1 卸载完成。%n%n个别文件无法自动删除，可稍后手动清理。
StatusClosingApplications=正在关闭相关程序…

[CustomMessages]
; 这三条属于 {cm:...} 自定义消息命名空间（Default.isl 里在 [CustomMessages] 节）
AdditionalIcons=附加任务：
CreateDesktopIcon=创建桌面快捷方式(&D)
LaunchProgram=安装完成后启动 %1
