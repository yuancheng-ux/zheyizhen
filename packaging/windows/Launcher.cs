// SPDX-License-Identifier: Apache-2.0
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
[assembly: AssemblyTitle("遮一帧")]
[assembly: AssemblyProduct("Zheyizhen")]
[assembly: AssemblyVersion("0.4.0.0")]
internal static class Launcher {
    [STAThread]
    private static void Main(string[] args) {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        try {
            string file = args.Length == 1 ? Path.GetFullPath(args[0]) : null;
            string cmd = "-B -X utf8 editor.py";
            if (file != null && File.Exists(file) && file.EndsWith(".mp4",StringComparison.OrdinalIgnoreCase))
                cmd += " \"" + file + "\"";
            var info = new ProcessStartInfo(Path.Combine(dir, "pythonw.exe"), cmd);
            info.WorkingDirectory = dir;
            info.UseShellExecute = false;
            using (Process editor = Process.Start(info)) {
                editor.WaitForExit();
                if (editor.ExitCode != 0)
                    MessageBox.Show("编辑器异常退出。请检查可用内存和安装文件。", "遮一帧");
            }
        } catch (Exception error) {
            MessageBox.Show("无法启动编辑器。\n" + error.Message, "遮一帧");
        }
    }
}
