using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Threading;

[assembly: AssemblyTitle("学习通本地连播 · 安装助手")]
[assembly: AssemblyVersion("3.8.1.0")]

class Setup {
    static string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static string root = Path.Combine(local, "Programs", "XuexitongLocal");
    static string app;
    static bool test;
    static int Run(string file, string args) {
        var info = new ProcessStartInfo(file, args) {
            WorkingDirectory = app, UseShellExecute = false
        };
        info.EnvironmentVariables["PYTHONUTF8"] = "1";
        using (var p = Process.Start(info)) {
            p.WaitForExit();
            return p.ExitCode;
        }
    }
    static string Python() {
        foreach (var candidate in new [] {
            Path.Combine(local, @"Programs\Python\Python313\python.exe"),
            Path.Combine(Environment.SystemDirectory, @"..\py.exe"),
            "py.exe", "python.exe"
        }) {
            try {
                string opt = Path.GetFileName(candidate) == "py.exe" ? "-3 " : "";
                if (Run(candidate, opt + "-I -c \"import sys, tkinter, venv, ensurepip; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,14) and sys.maxsize>2**32 else 1)\"") == 0)
                    return candidate;
            } catch (System.ComponentModel.Win32Exception) {}
        }
        return null;
    }
    static void Extract() {
        Directory.CreateDirectory(app);
        using (var zip = new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("payload"), ZipArchiveMode.Read)) {
            foreach (var entry in zip.Entries) {
                var path = Path.GetFullPath(Path.Combine(root, entry.FullName));
                if (!path.StartsWith(root + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException();
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                entry.ExtractToFile(path, true);
            }
        }
    }
    static void Link(string dir, string name, string target) {
        Directory.CreateDirectory(dir);
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(Path.Combine(dir, name + ".lnk"));
        link.TargetPath = Path.Combine(root, target);
        link.WorkingDirectory = root;
        link.Save();
    }
    static void Install() {
        Console.WriteLine("学习通本地连播 3.8.1  ·  Windows x64 在线安装");
        Console.WriteLine("安装到 " + root);
        Console.WriteLine("安装只配置运行环境。Ollama 和模型可在安装完成后选装。");
        if (!Environment.Is64BitOperatingSystem) throw new Exception("请使用 64 位 Windows。");
        Console.WriteLine("[1/4] 解压程序文件");
        Extract();
        Console.WriteLine("[2/4] 检查 Python 与 Tk");
        string py = Python();
        if (py == null && !test) {
            Console.WriteLine("正在通过 WinGet 安装当前用户版 Python 3.13。");
            try {
                Run("winget.exe", "install --id Python.Python.3.13 -e --scope user --source winget --silent");
            } catch (System.ComponentModel.Win32Exception) {}
            py = Python();
        }
        if (py == null) throw new Exception("请从 https://www.python.org/downloads/windows/ 安装 64 位 Python 3.13，包含 Tcl/Tk、pip 和启动器，再重试。");
        string opt = Path.GetFileName(py) == "py.exe" ? "-3 " : "";
        if (Run(py, opt + "-I -m venv .venv") != 0) throw new Exception("创建虚拟环境失败。请检查 Python 安装。");
        py = Path.Combine(app, @".venv\Scripts\python.exe");
        Console.WriteLine("[3/4] 安装 Playwright，检测可用浏览器");
        if (Run(py, "-m pip install --disable-pip-version-check --only-binary=:all: --timeout 60 -r requirements.txt") != 0)
            throw new Exception("请检查 PyPI 网络连接和磁盘空间，再运行安装程序。");
        if (Run(py, "boot.py check") != 0 || Run(py, "app.py check") != 0) throw new Exception("启动器检查失败。");
        var status = Run(py, "app.py doctor");
        if (status == 3 && Run(py, "-m playwright install chromium") == 0)
            status = Run(py, "app.py doctor");
        if (status != 0) throw new Exception("浏览器未就绪。请安装或更新 Edge / Chrome，再重试。");
        Console.WriteLine("[4/4] 创建快捷方式");
        string desktop = test ? Path.Combine(root,"Desktop") : Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        string menu = Path.Combine(test ? root : Environment.GetFolderPath(Environment.SpecialFolder.Programs), "学习通本地连播");
        try {
            Link(menu, "学习通本地连播", "一键开始.cmd");
            Link(menu, "课程与设置", "更换课程与设置.cmd");
            Link(menu, "配置本地模型", "配置本地模型.cmd");
            Link(menu, "离线自检", "离线自检.cmd");
            Link(menu, "使用说明", "使用说明.txt");
            Link(desktop, "学习通本地连播", "一键开始.cmd");
        } catch (Exception e) {
            if (test) throw;
            Console.WriteLine("无法创建全部快捷方式，可从安装目录启动。 " + e.Message);
        }
        Console.WriteLine("安装完成。可通过桌面快捷方式启动，或在开始菜单中配置本地模型。");
        if (!test && Run(py, "boot.py settings") != 0) throw new Exception("请在安装目录运行离线自检。");
    }
    static int Main(string[] args) {
        Console.OutputEncoding = Encoding.UTF8;
        test = args.Length == 1 && args[0] == "--test";
        if (test) root = Path.Combine(Environment.CurrentDirectory, "installer-test");
        app = Path.Combine(root,"app");
        using (var mutex = new Mutex(false, @"Local\XuexitongLocalSetup")) {
            try {
                if (!mutex.WaitOne(0)) throw new Exception("已有安装程序在运行。");
                Install();
                return 0;
            } catch (Exception e) {
                Console.Error.WriteLine("安装未完成。 " + e.Message);
                if (!test) { Console.WriteLine("按回车退出。"); Console.ReadLine(); }
                return 1;
            }
        }
    }
}
