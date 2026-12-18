# 学习通本地连播 · Windows 安装版

**[点击这里下载安装包（Windows 64 位）](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/download/v3.9.0/Xuexitong-3.9.0-win-x64-Setup.exe)**

第一次用，只需要下载 **一个 EXE 文件**。双击后，程序会自己安装运行环境、浏览器组件和 Ollama，再下载本地模型。无需打开终端、复制命令、注册 Ollama 账号或填写 API 密钥。

> 使用前请确认课程允许自动化。此工具由个人开发，与平台无隶属关系。模型可能答错，实际播放和提交会影响学习记录。新安装默认关闭自动提交。登录和验证由你本人完成。

## 第一次用，跟着这 3 步走

### 第 1 步　下载到电脑

1. 建议使用 Windows 11 的 64 位电脑，接通电源，保持联网，系统盘建议留出 **至少 12 GB**。Mac 和手机不能运行这个 EXE。
2. 点击上面的蓝色下载链接。下载完成后，按 **Ctrl + J** 打开浏览器的下载记录，找到 **`Xuexitong-3.9.0-win-x64-Setup.exe`**。如果电脑隐藏了文件扩展名，文件名会以 **Setup** 结尾。
3. 如果你打开的是 [版本下载页](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/tag/v3.9.0)，请在 **Assets** 下面选以 **Setup.exe** 结尾的文件。其他文件可以忽略。

安装器本身很小，双击后才会联网下载。全新电脑仅 Ollama 和模型合计约 **5.4 GB**，另有 Python、浏览器等组件。使用手机热点时请留意流量。已有的本机模型会优先复用。

### 第 2 步　双击安装，等面板自动出现

升级前先保存未提交的内容，在旧面板点「停止」，关掉旧面板。双击刚刚下载的 **Setup.exe**，会出现「学习通本地连播 · 安装 3.9.0」窗口。安装时可以最小化，请保持联网，不要让电脑休眠。

| 看到的步骤 | 电脑正在做什么 | 你要做什么 |
| --- | --- | --- |
| 1 / 5 | 解压程序 | 等待即可 |
| 2 / 5 | 检查或安装 Python，准备运行环境 | 不用改系统设置 |
| 3 / 5 | 安装浏览器组件，检查能否启动浏览器 | 不用手动下载浏览器驱动 |
| 4 / 5 | 创建桌面和开始菜单快捷方式 | **先别点桌面图标**，还差最后一步 |
| 5 / 5 | 安装 Ollama、下载模型、核对模型列表并保存设置 | 这一步通常最久。若出现 Ollama 窗口，无需在里面输入任何内容 |

**怎样算装好了？** 安装窗口自动关闭，出现「学习通 · 本地连播」面板。新安装会显示 **已配置模型　qwen3.5:4b**。如果原来选过其他已安装的本机模型，会保留原来的模型名。出现「手动作答模式」表示当前未配置模型。

### 第 3 步　登录和选择课程

1. 点面板绿色的 **「开始连播」**，等待新的浏览器窗口打开。
2. 用手机在学习通官方登录页扫码，自己完成验证。不要把密码、验证码或登录二维码发给别人。
3. 在新窗口打开你要使用的课程，进入「章节」。程序会尝试打开首个明确标为未完成的小节。没有自动进入时，**自己点一下要看的小节**。
4. 看到「正在播放」后，保持课程标签在前台。遇到练习，可点 **「查看识题」** 核对题目、选项和建议。确认无误后，再自行决定是否提交。

**下次使用**　直接双击桌面「学习通本地连播」。不必重复运行安装包。需要暂时离开时点面板上的「暂停」，结束时点「停止」。

## 安装遇到问题，先看这里

| 你遇到的情况 | 接下来怎么做 |
| --- | --- |
| 安装窗口一直显示 5 / 5 | 看下面的文字和百分比。Ollama 和模型是两次下载，第二次进度从头计算。提示校验时请等一会儿。 |
| 提示下载中断或配置未完成 | 模型下载最多自动尝试 3 次。检查网络和剩余空间，点 **「重新尝试」**。窗口关了就再双击同一个 EXE。 |
| 暂时下载不了模型 | 点 **「先用基础功能」**，可以先播放、自己做题。网络恢复后，关闭面板再双击原安装包即可补装。 |
| 提示找不到模型，或者模型没有响应 | 在 Windows 开始菜单搜索 **Ollama** 并打开。等一会儿，再双击同一个安装包。自定义模型名填错时，请在「课程与设置」中改正或清空后保存。 |
| 没有桌面图标 | 按 **Win + R**，粘贴 `%LOCALAPPDATA%\Programs\XuexitongLocal` 并按回车，双击「一键开始.cmd」。 |
| 不确定程序能不能运行 | 在开始菜单找到「学习通本地连播 → 离线自检」。看到 `ALL TESTS PASSED` 表示模拟页面通过。自检不登录真实课程，也不测试真实模型答题质量。 |
| 安装包被系统拦截 | 发行包没有代码签名。请核对下载来源和下方校验值。如设备受学校或单位管理，请联系管理员，不要关闭系统防护。 |

## 想自己调整设置

- **固定课程**　停止当前任务，点「设置」，把课程完整名称填入第一栏，点「保存设置」。有同名课程时在网页手动选择。想每次手选就留空。
- **只想手动作答**　在「设置」中关闭自动提交，清空「本机答题模型」并保存。更改在下次启动任务时生效。
- **修复模型**　开始菜单的「配置本地模型」是备用工具。只有单独打开它时才需要输入 `Y` 并回车。正常使用一键安装包不需要这一步。
- **更换电脑**　分享[安装包下载链接](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/download/v3.9.0/Xuexitong-3.9.0-win-x64-Setup.exe)即可。不要发送已使用的程序目录，里面可能包含个人登录状态。

<details>
<summary>播放、练习和暂停的详细规则</summary>

| 场景 | 面板行为与操作 |
| --- | --- |
| 视频播放 | 默认静音、正常速度。保持课程标签可见。程序将浏览器指针移到播放器内，不会锁定系统鼠标。用面板上的「暂停」可以主动停止恢复。 |
| 切换到章节测验 | 同一地址出现新的题目也会进入测验。视频中途的互动题单独处理。 |
| 临时卡顿 | 切换通常先等 20 秒，已有测验加载提示时先等 45 秒。随后最多恢复 3 次，每次观察 4、6、10 秒。检测到进展即继续，不反复点击「下一节」。 |
| 文字或题图 | 可在「查看识题」中检查原文、选项和建议。特殊字体或图片题可能触发局部截图。无法定位或不确定时请手动处理。 |
| 提交练习 | 默认由你核对。仅在明确获准的实验中才可选择自动提交。遇到答案变化、验证、考试或缺少回执时会暂停。未收到回执，先在平台核对记录。 |
| 退出 | 面板「停止」会关闭专用浏览器。默认上限为 8 小时或 120 次切换。进度以平台记录为准。 |

</details>

<details>
<summary>特殊情况：手动安装 Ollama、磁盘位置与卸载</summary>

安装器默认使用 [Ollama 官方 Windows 发行包](https://github.com/ollama/ollama/releases/tag/v0.40.23)，下载后核对 SHA-256。你也可以先从 [Ollama 官网](https://ollama.com/download/windows) 手动安装，再双击本项目的安装包。原有的模型目录不会被修改。如果想把模型放到其他磁盘，请先按 [Windows 官方说明](https://docs.ollama.com/windows) 配置模型目录，再启动 Ollama。

需要手动检查时，打开 PowerShell 依次运行以下命令。最后一条应列出 `qwen3.5:4b`。详见 [模型说明](https://ollama.com/library/qwen3.5:4b)、[下载接口](https://docs.ollama.com/api/pull) 和 [本机模型列表](https://docs.ollama.com/api/tags)。

```powershell
ollama --version
ollama pull qwen3.5:4b
(Invoke-RestMethod http://127.0.0.1:11434/api/tags).models.name
```

- 找不到 Python 时，安装器尝试通过 [WinGet](https://learn.microsoft.com/windows/package-manager/winget/install) 安装 Python 3.13，仍不可用时从 [Python 官网](https://www.python.org/downloads/windows/) 下载并校验安装包。手动安装时请保留 Tcl/Tk 和 pip。
- 浏览器无法启动或播放时，请先更新 Edge / Chrome。可以将 `XXT_BROWSER` 指定为浏览器程序的绝对路径。参考 [Playwright 浏览器说明](https://playwright.dev/python/docs/browsers)。
- 安装位置为 `%LOCALAPPDATA%\Programs\XuexitongLocal`。Ollama 安装包缓存位于 `%LOCALAPPDATA%\XuexitongLocal\Downloads`，安装成功后可清理此缓存。
- 切换账号或卸载前请先在网页退出登录、停止任务并关闭面板。删除 `app\.runtime` 会清除该副本的登录数据和偏好。卸载时删除程序目录与对应快捷方式即可。Python、浏览器、Ollama 和模型需另行管理。

</details>

## 数据与反馈

浏览器资料、登录状态、课程信息、日志和练习截图可能保存在 `app\.runtime`。启用模型后，程序将题目或题图发送到 `127.0.0.1:11434`。请在可信任的个人计算机上使用。**对外分享时只发送 Release 链接或原始安装包**，不要转发运行过的文件夹。

请在 [Issues](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/issues) 提供程序版本、系统版本、浏览器类型、复现步骤和脱敏后的错误提示。请勿附带账号、验证码、Cookie、个人题图、带参数的课程链接或整个运行目录。

## 校验文件与开发者说明

[脚本 ZIP](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/download/v3.9.0/Xuexitong-3.9.0-win-x64-Portable.zip) 需要自行准备 Python。普通用户建议选择页首 EXE。在下载文件夹打开 PowerShell，运行 `Get-FileHash .\Xuexitong-3.9.0-win-x64-Setup.exe -Algorithm SHA256`，将结果与 [SHA256SUMS.txt](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/download/v3.9.0/SHA256SUMS.txt) 对比。

### 从源码运行与构建

在项目根目录打开 PowerShell，安装带 Tk 的 Python 3.13。以下命令使用独立虚拟环境。

```powershell
py -3.13 -m venv app\.venv
.\app\.venv\Scripts\python.exe -m pip install -r app\requirements.txt
.\app\dot.cmd setup
.\app\dot.cmd selftest
.\更换课程与设置.cmd
```

核心代码位于 `app/engine.py`（流程与重试）、`app/screen.js`（页面识别）、`app/quiz.py`（题目与模型）、`app/gui.py`（控制面板）。测试位于 `localtest.py`、`selftest.py` 和 `integration.py`。

Windows x64 上运行 `py -3 installer\build.py` 即可用 .NET Framework 4.x 的 C# 编译器生成 `dist` 下的在线安装包、脚本 ZIP 和 SHA-256 清单。构建脚本只收录指定项目文件。运行 `./dist/Xuexitong-3.9.0-win-x64-Setup.exe --test` 可在当前目录的 `installer-test` 中验证安装，不创建真实桌面快捷方式，不自动安装 Python 或 Ollama，也不打开课程。使用 `--test-local` 可额外验证已运行的 Ollama 和本地模型，测试设置写入隔离目录。运行 `py -3 installer\test_setup.py` 可测试安装、下载重试和失败保护。

## 版本说明

**v3.9.0** 将 Ollama 和本地模型集成到中文安装向导。双击即可自动配置，复用已安装的本地模型。模型下载失败时可重试，或先使用基础功能。

本仓库暂未指定开源许可证。第三方软件、模型和平台内容遵循各自的使用条款。
