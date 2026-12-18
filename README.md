# 学习通本地连播

在 Windows 上打开独立的课程浏览器，用一个小面板控制播放、切换章节和核对练习。可选用本机 Ollama 识别题图、生成答案建议。首次使用时课程名和模型名留空，自动提交关闭。

**[下载 Windows x64 在线安装包](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/download/v3.8.1/Xuexitong-3.8.1-win-x64-Setup.exe)** · [免安装脚本 ZIP](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/download/v3.8.1/Xuexitong-3.8.1-win-x64-Portable.zip) · [校验值与版本说明](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/tag/v3.8.1)

> 独立开发的非官方工具。仅在允许自动化的课程和教学实验中使用。实际播放、选择和提交可能改变学习记录。请先运行离线自检，核对模型建议。登录、验证和考试需本人处理。

## 1 · 第一次使用

建议使用 Windows 11 x64，配备 Chrome 或 Edge，安装时保持联网。首次安装无需提前准备 Python，也无需安装 Dot。想手动作答可以跳过整个模型配置步骤。

1. 下载上方 **Setup.exe**，双击运行。若正在升级，先保存未提交的内容，停止连播并关掉面板。
2. 安装器优先复用带 Tk 和 pip 的 64 位 Python 3.10–3.14。找不到时会尝试通过 [WinGet](https://learn.microsoft.com/windows/package-manager/winget/install) 为当前用户安装 Python 3.13。随后创建独立环境，从 PyPI 安装 Playwright 1.58.0。找不到可用浏览器时会尝试下载 Chromium。
3. 安装结束会打开设置。课程名留空可手动选择，填入完整课程名可匹配唯一同名课程。第一次建议暂时取消勾选「自动进入首个明确未完成的小节」，点「保存设置」。
4. 在开始菜单的「学习通本地连播」文件夹里运行「离线自检」。看到 `ALL TESTS PASSED` 后关闭测试窗口。自检使用模拟页面，缺少依赖时会先联网配置。
5. 在面板点「开始连播」，或以后双击桌面「学习通本地连播」。本人在官方网页扫码登录并打开获准的课程。发现多个同名课程或小节定位不明确时，请在浏览器手动选择。

安装位置为 `%LOCALAPPDATA%\Programs\XuexitongLocal`。安装器没有代码签名。可在 PowerShell 用 `Get-FileHash .\Xuexitong-3.8.1-win-x64-Setup.exe -Algorithm SHA256` 与同版本的 [SHA256SUMS.txt](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/releases/download/v3.8.1/SHA256SUMS.txt) 比对。组织策略禁止运行时请联系管理员，或在允许的环境中从源码运行。

### 已安装 Python，想直接用 ZIP

完整解压到有写入权限的文件夹，再双击「离线自检.cmd」。通过后运行「更换课程与设置.cmd」，保存后点「开始连播」。之后用「一键开始.cmd」。请保留 `app` 目录和启动脚本之间的位置关系。

## 2 · 配置 Ollama（可选）

| 你的情况 | 推荐操作 |
| --- | --- |
| 只需播放，自己做题 | 模型名留空。遇到题目后在网页作答。 |
| 第一次使用本地模型 | 关闭面板，打开开始菜单里的「配置本地模型」。 |
| 已安装 Ollama 和视觉模型 | 确认服务在运行，执行 `ollama list`，把完整模型名填到「设置 → 本机答题模型」。 |

### 使用配置助手

在开始菜单或安装文件夹双击「配置本地模型.cmd」。确认磁盘空间和提示后输入 `Y`。助手优先复用已安装的 Ollama。缺少时会从 [Ollama 官方发布页](https://github.com/ollama/ollama/releases/tag/v0.40.23) 分段下载固定版本的 Windows 安装程序，核对 SHA-256 后打开安装向导。请按向导完成安装并保持 Ollama 运行。

助手会拉取 `qwen3.5:4b`。若未配置其他模型，助手会写入模型名并关闭自动提交。已有其他模型时保留原设置。安装包缓存位于 `%LOCALAPPDATA%\XuexitongLocal\Downloads`，中断后可重新打开助手继续下载。无需 E 盘，不修改现有模型目录。

### 手动安装与验证

1. 查看 [Ollama 的 Windows 系统要求](https://docs.ollama.com/windows)，下载 [官方 Windows 安装程序](https://ollama.com/download/windows) 并运行。建议为程序、下载缓存和模型合计预留至少 12 GB。模型推理还需要可用内存，实际速度取决于硬件。
2. 从开始菜单打开 Ollama。重新打开 PowerShell，依次执行下列命令。模型文件约 3.3 GB，详见 [Qwen3.5 4B 模型页](https://ollama.com/library/qwen3.5:4b)。

```powershell
ollama --version
ollama pull qwen3.5:4b
ollama list
(Invoke-RestMethod http://127.0.0.1:11434/api/tags).models.name
```

3. 确认最后两步均出现 `qwen3.5:4b`。若连接失败，检查系统托盘中的 Ollama，或在单独窗口运行 `ollama serve`，已有服务时无需重复启动。可参考 [本机模型列表接口](https://docs.ollama.com/api/tags)。
4. 停止当前任务，在连播设置中填入 `qwen3.5:4b` 并保存。下次启动生效。自检使用模拟模型响应。首次使用真实模型时，请在获准的实验练习中核对识别效果。请使用确实下载到本机且支持图片的模型，程序只连接本机默认端口，不需要填写 API 密钥。

## 3 · 播放、练习与恢复

| 场景 | 面板行为与操作 |
| --- | --- |
| 视频播放 | 默认静音、正常速度。保持课程标签可见。程序将浏览器指针移到播放器内，不会锁定系统鼠标。用面板上的「暂停」可以主动停止恢复。 |
| 切换到章节测验 | 同一地址出现新的题目也会进入测验。视频中途的互动题单独处理。 |
| 临时卡顿 | 切换通常先等 20 秒，已有测验加载提示时先等 45 秒。随后最多恢复 3 次，每次观察 4、6、10 秒。检测到进展即继续，不反复点击「下一节」。 |
| 文字或题图 | 可在「查看识题」中检查原文、选项和建议。特殊字体或图片题可能触发局部截图。无法定位或不确定时请手动处理。 |
| 提交练习 | 默认由你核对。仅在明确获准的实验中才可选择自动提交。遇到答案变化、验证、考试或缺少回执时会暂停。未收到回执，先在平台核对记录。 |
| 退出 | 面板「停止」会关闭专用浏览器。默认上限为 8 小时或 120 次切换。进度以平台记录为准。 |

## 4 · 常见问题

- **安装找不到 Python 或 WinGet**　从 [Python 官网](https://www.python.org/downloads/windows/) 安装 64 位 Python 3.13，保留 Tcl/Tk、pip 和启动器。安装后重新运行 Setup.exe。
- **浏览器启动失败或视频无法解码**　安装或更新 Edge / Chrome。也可以将环境变量 `XXT_BROWSER` 设为本机浏览器可执行文件的绝对路径，再重新打开程序。参考 [Playwright 浏览器文档](https://playwright.dev/python/docs/browsers)。
- **模型下载缓慢或中断**　重新运行配置助手，或手动安装后再次运行 `ollama pull qwen3.5:4b`。若安装包校验失败，请停止使用该文件，改从官方渠道获取。
- **窗口显示已暂停**　检查浏览器是否在前台、是否有验证窗口、未完成的课件或未确认的提交结果。处理后再点「继续」。
- **要切换账号或卸载**　先在网页退出登录并关闭程序。移除 `app\.runtime` 会清除该副本的登录资料、偏好和临时数据。卸载时删除安装目录和相应的桌面、开始菜单快捷方式，需要时单独清理安装包缓存。共享的 Python、浏览器、Ollama 和模型不会随之删除。

## 5 · 数据与反馈

浏览器资料、登录状态、课程信息、日志和练习截图可能保存在 `app\.runtime`。启用模型后，程序将题目或题图发送到 `127.0.0.1:11434`。请在可信任的个人计算机上使用。**对外分享时只发送 Release 链接或原始安装包**，不要转发运行过的文件夹。

请在 [Issues](https://github.com/SheinHsin/xuexitong-autosetup-foropensource/issues) 提供程序版本、系统版本、浏览器类型、复现步骤和脱敏后的错误提示。请勿附带账号、验证码、Cookie、个人题图、带参数的课程链接或整个运行目录。

## 6 · 从源码运行与构建

在项目根目录打开 PowerShell，安装带 Tk 的 Python 3.13。以下命令使用独立虚拟环境。

```powershell
py -3.13 -m venv app\.venv
.\app\.venv\Scripts\python.exe -m pip install -r app\requirements.txt
.\app\dot.cmd setup
.\app\dot.cmd selftest
.\更换课程与设置.cmd
```

核心代码位于 `app/engine.py`（流程与重试）、`app/screen.js`（页面识别）、`app/quiz.py`（题目与模型）、`app/gui.py`（控制面板）。测试位于 `localtest.py`、`selftest.py` 和 `integration.py`。

Windows x64 上运行 `py -3 installer\build.py` 即可用 .NET Framework 4.x 的 C# 编译器生成 `dist` 下的在线安装包、脚本 ZIP 和 SHA-256 清单。构建脚本只收录指定项目文件。运行 `./dist/Xuexitong-3.8.1-win-x64-Setup.exe --test` 可在当前目录的 `installer-test` 中验证安装，不创建真实桌面快捷方式，不自动安装 Python 或打开课程。

## 版本说明

**v3.8.1** 是基于 v3.8 的首个公开发行版。新增 Windows 安装器、独立环境和快捷方式，清空预设课程名，调整 Ollama 配置助手以复用现有安装。

本仓库暂未指定开源许可证。第三方软件、模型和平台内容遵循各自的使用条款。
