using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using System.Net;
using System.Security.Cryptography;

[assembly: AssemblyTitle("学习通本地连播 · 安装助手")]
[assembly: AssemblyVersion("3.9.0.0")]

partial class Setup {
    static string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static string root = Path.Combine(local, "Programs", "XuexitongLocal");
    static string app;
    static bool test, checkLocal, basicReady;
    static string modelError;
    static int Run(string file, string args, bool model = false) {
        var info = new ProcessStartInfo(file, args) {
            WorkingDirectory = app, UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true, RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8
        };
        info.EnvironmentVariables["PYTHONUTF8"] = "1";
        using (var p = new Process { StartInfo = info }) {
            p.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e) {
                if (model && !String.IsNullOrWhiteSpace(e.Data)) {
                    if (e.Data.StartsWith("配置未完成")) modelError = e.Data;
                    Report(5, "配置 Ollama 和本地模型", e.Data);
                } else if (test) Console.WriteLine(e.Data);
            };
            p.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e) {
                if (test && e.Data != null) Console.Error.WriteLine(e.Data);
            };
            p.Start();
            p.BeginOutputReadLine();
            p.BeginErrorReadLine();
            p.WaitForExit();
            return p.ExitCode;
        }
    }
    static void InstallPython() {
        const string sha = "5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190";
        const string url = "https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe";
        string file = Path.Combine(root, "python-3.13.17-amd64.exe");
        Report(2, "安装运行环境", "正在从 Python 官网下载并核对安装包。");
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        using (var client = new WebClient()) client.DownloadFile(url, file);
        using (var stream = File.OpenRead(file))
        using (var hash = SHA256.Create()) {
            if (BitConverter.ToString(hash.ComputeHash(stream)).Replace("-", "").ToLowerInvariant() != sha)
                throw new Exception("Python 安装包校验失败。请检查网络后重试。");
        }
        if (Run(file, "/quiet InstallAllUsers=0 Include_launcher=0 Include_tcltk=1 Include_pip=1 Include_test=0 PrependPath=0 AssociateFiles=0") != 0)
            throw new Exception("Python 安装未完成。请检查磁盘空间或修复已有的 Python 3.13。");
    }
    static bool CanRunPython(string path) {
        if (!File.Exists(path)) return false;
        try {
            string opt = Path.GetFileName(path) == "py.exe" ? "-3 " : "";
            return Run(path, opt + "-I -c \"import sys, tkinter, venv, ensurepip; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,14) and sys.maxsize>2**32 else 1)\"") == 0;
        } catch (System.ComponentModel.Win32Exception) { return false; }
    }
    static string Python() {
        foreach (var candidate in new [] {
            Path.Combine(local, @"Programs\Python\Python313\python.exe"),
            Path.Combine(Environment.SystemDirectory, @"..\py.exe"),
            Path.Combine(local, @"Programs\Python\Launcher\py.exe")
        }) {
            if (CanRunPython(candidate)) return candidate;
        }
        foreach (string item in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';')) {
            string folder = item.Trim().Trim('"');
            if (!Path.IsPathRooted(folder) || folder.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) >= 0) continue;
            string candidate = Path.Combine(folder,"python.exe");
            if (CanRunPython(candidate)) return candidate;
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
        basicReady = false;
        modelError = null;
        if (!Environment.Is64BitOperatingSystem) throw new Exception("请使用 64 位 Windows。");
        Report(1,"准备程序文件","正在解压到当前用户的应用程序目录。");
        Extract();
        Report(2,"配置运行环境","正在检查 Python 并准备独立环境。");
        string py = Python();
        if (py == null && !test) {
            Report(2,"安装运行环境","正在通过 Windows 软件包管理器安装 Python 3.13。");
            try {
                Run(Path.Combine(local, @"Microsoft\WindowsApps\winget.exe"), "install --id Python.Python.3.13 -e --scope user --source winget --silent --disable-interactivity");
            } catch (System.ComponentModel.Win32Exception) {}
            py = Python();
            if (py == null) {
                InstallPython();
                py = Python();
            }
        }
        if (py == null) throw new Exception("请从 https://www.python.org/downloads/windows/ 安装 64 位 Python 3.13，包含 Tcl/Tk、pip 和启动器，再重试。");
        string opt = Path.GetFileName(py) == "py.exe" ? "-3 " : "";
        if (Run(py, opt + "-I -m venv .venv") != 0) throw new Exception("创建虚拟环境失败。请检查 Python 安装。");
        py = Path.Combine(app, @".venv\Scripts\python.exe");
        Report(3,"配置浏览器","正在安装浏览器组件并检查浏览器能否启动。");
        if (Run(py, "-m pip install --disable-pip-version-check --only-binary=:all: --timeout 60 -r requirements.txt") != 0)
            throw new Exception("请检查 PyPI 网络连接和磁盘空间，再运行安装程序。");
        if (Run(py, "boot.py check") != 0 || Run(py, "app.py check") != 0) throw new Exception("启动器检查失败。");
        var status = Run(py, "app.py doctor");
        if (status == 3 && Run(py, "-m playwright install chromium") == 0)
            status = Run(py, "app.py doctor");
        if (status != 0) throw new Exception("浏览器未就绪。请安装或更新 Edge / Chrome，再重试。");
        Report(4,"创建快捷方式","正在添加桌面图标和开始菜单入口。");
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
        basicReady = true;
        Report(5,"配置 Ollama 和本地模型","正在检查已安装的服务和模型。");
        if ((!test || checkLocal) && Run(py, "-u model_setup.py --auto" + (checkLocal ? " --check-local" : ""), true) != 0)
            throw new Exception(modelError ?? "未能配置模型。请检查网络、磁盘空间和 Ollama 服务。");
    }
    [STAThread]
    static int Main(string[] args) {
        checkLocal = args.Length == 1 && args[0] == "--test-local";
        test = checkLocal || (args.Length == 1 && args[0] == "--test");
        if (test) root = Path.Combine(Environment.CurrentDirectory, "installer-test");
        app = Path.Combine(root,"app");
        using (var mutex = new Mutex(false, @"Local\XuexitongLocalSetup")) {
            try {
                if (!mutex.WaitOne(0)) throw new Exception("已有安装程序在运行。");
                if (test) Install();
                else { Application.EnableVisualStyles(); ShowInstaller(); }
                return 0;
            } catch (Exception e) {
                if (test) Console.Error.WriteLine(e.Message);
                else MessageBox.Show(e.Message, "安装未完成");
                return 1;
            }
        }
    }
}
