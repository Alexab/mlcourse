using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Win32;

namespace MLCourse.Setup
{
    /// <summary>Найденный Python и результат его проверки (probe.py).</summary>
    internal sealed class PythonInfo
    {
        public string Exe;
        public string Source;            // откуда узнали: py, реестр, PATH
        public string Version = "";
        public int Bits;
        public bool Suitable;
        public readonly List<string> Problems = new List<string>();
        public readonly List<string> Notes = new List<string>();

        public string Title
        {
            get { return "Python " + Version + " (" + Bits + " бит) — " + Exe; }
        }

        public override string ToString() { return Title; }
    }

    internal sealed class SystemReport
    {
        public InstallRecord Existing;
        public string ExistingDir { get { return Existing == null ? null : Existing.ProgramDir; } }
        public List<PythonInfo> Found;
        public IEnumerable<PythonInfo> SuitablePythons { get { return Found.Where(p => p.Suitable); } }

        public string Describe(bool lite)
        {
            var lines = new List<string> { Environment.OSVersion.VersionString + " x64",
                lite ? "Lite · проверка пакетов по SHA-256" : "Offline · все зависимости в комплекте" };
            if (Existing != null) lines.Add("ML Course " + Existing.Version + "  " + Existing.ProgramDir);
            foreach (var p in Found)
            {
                lines.Add(p.Title + "  (" + p.Source + ")");
                lines.Add(p.Suitable ? "  подходит" : "  " + string.Join(", ", p.Problems));
            }
            return string.Join("\n", lines);
        }
    }

    internal static class Analysis
    {
        public static List<PythonInfo> Detect(string selected, Action<string> log)
        {
            var result = FindPythons(log);
            if (!string.IsNullOrWhiteSpace(selected) && !result.Any(p=>Engine.SameDirectory(p.Exe, selected)))
                result.Add(new PythonInfo { Exe = Path.GetFullPath(selected), Source = "выбор пользователя" });
            foreach (var p in result)
            {
                int rc;
                string output = Proc.Capture(p.Exe, new[] { "-I", "-B", "-c",
                    "import sys,struct,venv,ensurepip,sysconfig;print('%d.%d.%d'%sys.version_info[:3],struct.calcsize('P')*8,sys.implementation.name,int(sys.prefix==sys.base_prefix),sysconfig.get_platform(),sysconfig.get_config_var('Py_GIL_DISABLED') or 0)" }, 8000, out rc);
                var parts = (output ?? "").Trim().Split(' ');
                if (rc != 0 || parts.Length != 6) p.Problems.Add("нет venv/ensurepip или не запускается");
                else
                {
                    p.Version=parts[0]; int.TryParse(parts[1], out p.Bits);
                    if (!p.Version.StartsWith("3.13.") || p.Bits!=64 || parts[2]!="cpython" ||
                        parts[4]!="win-amd64" || parts[5]!="0") p.Problems.Add("нужен CPython 3.13 x64 со стандартным GIL");
                    if (parts[3]!="1") p.Problems.Add("укажите исходный интерпретатор вместо venv");
                }
                p.Suitable=p.Problems.Count==0;
                log("Проверен " + p.Title);
            }
            return result;
        }

        static List<PythonInfo> FindPythons(Action<string> log)
        {
            var found = new Dictionary<string, PythonInfo>(StringComparer.OrdinalIgnoreCase);
            Action<string, string> add = (exe, source) =>
            {
                if (string.IsNullOrEmpty(exe)) return;
                try { exe = Path.GetFullPath(exe.Trim().Trim('"')); } catch (Exception) { return; }
                if (!File.Exists(exe) || IsStoreAlias(exe)) return;
                PythonInfo p;
                if (found.TryGetValue(exe, out p)) { if (!p.Source.Contains(source)) p.Source += ", " + source; return; }
                found[exe] = new PythonInfo { Exe = exe, Source = source };
            };

            // 1) лаунчер py
            int rc;
            string py = Proc.Capture("py", new[] { "--list-paths" }, 15000, out rc);
            if (py != null && rc == 0)
                foreach (string line in py.Split('\n'))
                {
                    var m = Regex.Match(line, @"(\S:\\.*?python[w]?\.exe)\s*$", RegexOptions.IgnoreCase);
                    if (m.Success) add(m.Groups[1].Value, "py");
                }

            // 2) реестр по PEP 514
            foreach (var hive in new[] { RegistryHive.CurrentUser, RegistryHive.LocalMachine })
                foreach (var view in new[] { RegistryView.Registry64, RegistryView.Registry32 })
                {
                    try
                    {
                        using (var baseKey = RegistryKey.OpenBaseKey(hive, view))
                        using (var pyKey = baseKey.OpenSubKey(@"Software\Python"))
                        {
                            if (pyKey == null) continue;
                            foreach (string company in pyKey.GetSubKeyNames())
                            {
                                if (company == "PyLauncher") continue;
                                using (var ck = pyKey.OpenSubKey(company))
                                    foreach (string tag in ck.GetSubKeyNames())
                                        using (var ip = ck.OpenSubKey(tag + @"\InstallPath"))
                                        {
                                            if (ip == null) continue;
                                            string exe = Convert.ToString(ip.GetValue("ExecutablePath"));
                                            if (string.IsNullOrEmpty(exe))
                                            {
                                                string dir = Convert.ToString(ip.GetValue(""));
                                                if (!string.IsNullOrEmpty(dir)) exe = Path.Combine(dir, "python.exe");
                                            }
                                            add(exe, "реестр");
                                        }
                            }
                        }
                    }
                    catch (Exception) { }
                }

            // 3) PATH
            foreach (string dir in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';'))
            {
                if (string.IsNullOrWhiteSpace(dir)) continue;
                try { add(Path.Combine(dir.Trim(), "python.exe"), "PATH"); } catch (Exception) { }
            }
            log("Найдено Python: " + found.Count);
            return found.Values.ToList();
        }

        /// <summary>Заглушка Microsoft Store (python.exe в WindowsApps нулевого размера).</summary>
        static bool IsStoreAlias(string exe)
        {
            if (exe.IndexOf(@"\Microsoft\WindowsApps\", StringComparison.OrdinalIgnoreCase) < 0) return false;
            try { return new FileInfo(exe).Length == 0; } catch (Exception) { return true; }
        }

    }
}
