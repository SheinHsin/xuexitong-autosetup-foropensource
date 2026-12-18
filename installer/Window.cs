using System;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;

partial class Setup {
    static Form window;
    static Label step, detail, note;
    static ProgressBar bar;
    static Button retry, basic;
    static bool busy;

    static void Report(int number, string title, string message) {
        if (test) { Console.WriteLine(title + "  " + message); return; }
        window.BeginInvoke((Action)delegate {
            step.Text = number + " / 5    " + title;
            bar.Value = number;
            detail.Text = message;
        });
    }

    static void BeginInstall(bool basicOnly) {
        if (busy) return;
        busy = true;
        basic.Visible = retry.Visible = false;
        step.ForeColor = Color.FromArgb(0, 103, 97);
        note.Text = "首次下载约 5.4 GB，另需运行组件。已有模型可跳过下载。";
        ThreadPool.QueueUserWorkItem(delegate {
            try {
                if (!basicOnly) Install();
                Report(5, "正在打开连播面板", "点击「开始连播」，再用手机扫码登录。");
                if (Run(Path.Combine(app, @".venv\Scripts\python.exe"), "boot.py idle") != 0)
                    throw new Exception("请在开始菜单运行「离线自检」。");
                window.BeginInvoke((Action)delegate { busy = false; window.Close(); });
            } catch (Exception e) {
                string message = e.Message;
                window.BeginInvoke((Action)delegate {
                    busy = false;
                    step.Text = basicReady ? "基础程序已安装，请检查下面的提示" : "安装尚未完成";
                    step.ForeColor = Color.FromArgb(165,69,20);
                    detail.Text = message;
                    note.Text = "可点击「重新尝试」，也可以关闭后再双击原安装包。";
                    retry.Visible = true;
                    basic.Visible = basicReady && !basicOnly;
                });
            }
        });
    }

    static Label Caption(string text, int y, int h, float size, bool bold) {
        var label = new Label { Text = text, Left = 28, Top = y, Width = 526, Height = h,
            Font = new Font("Microsoft YaHei UI", size, bold ? FontStyle.Bold : FontStyle.Regular),
            ForeColor = Color.FromArgb(26,56,61), AutoEllipsis = true };
        window.Controls.Add(label);
        return label;
    }

    static void ShowInstaller() {
        window = new Form { Text = "学习通本地连播  ·  安装 3.9.0",
            StartPosition = FormStartPosition.CenterScreen, ClientSize = new Size(584,314),
            BackColor = Color.White, FormBorderStyle = FormBorderStyle.FixedSingle,
            MaximizeBox = false, AutoScaleMode = AutoScaleMode.Dpi };
        Caption("学习通本地连播",22,40,17,true);
        step = Caption("准备安装",76,34,12,true);
        bar = new ProgressBar { Top = 118, Left = 28, Width = 526, Height = 9, Maximum = 5 };
        detail = Caption("",146,68,10,false);
        note = Caption("",215,43,9,false);
        retry = new Button { Text = "重新尝试", Left = 435, Top = 261, Width = 119, Height = 32, Visible = false };
        basic = new Button { Text = "先用基础功能", Left = 292, Top = 261, Width = 129, Height = 32, Visible = false };
        retry.Click += delegate { BeginInstall(false); };
        basic.Click += delegate { BeginInstall(true); };
        window.Controls.AddRange(new Control[]{bar,retry,basic});
        window.FormClosing += delegate(object sender, FormClosingEventArgs e) {
            if (busy && e.CloseReason == CloseReason.UserClosing) {
                e.Cancel = true;
                note.Text = "正在安装，可先最小化窗口。完成后会自动打开面板。";
            }
        };
        window.Shown += delegate { BeginInstall(false); };
        Application.Run(window);
    }
}
