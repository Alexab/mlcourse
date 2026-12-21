using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using Microsoft.Win32;

namespace MLCourse.Setup
{
    /// <summary>
    /// Удаление программы: ярлыки, запись в «Программы и компоненты», папка программы.
    /// Работы пользователя («Документы\MLCourse») не трогаются.
    /// </summary>
    internal static class Uninstaller
    {
        public static bool Remove(InstallRecord rec, Action<string> log)
        {
            Guid id;
            var registered = InstallRecord.Load(rec.ProgramDir);
            if (registered == null || rec.InstallId != registered.InstallId ||
                !Guid.TryParseExact(rec.InstallId, "N", out id) ||
                (File.GetAttributes(rec.ProgramDir) & FileAttributes.ReparsePoint) != 0) return false;
            if (LearnTrayControl.IsRunning(rec.LauncherExe))
            {
                log("Закройте ML Course через значок в области уведомлений и повторите удаление.");
                return false;
            }
            // Only version directories prepared by this installation. Never recurse into
            // the installation root, an old dev3 directory, or arbitrary user files.
            foreach (string dir in Directory.GetDirectories(rec.ProgramDir, "app-*"))
            {
                if ((File.GetAttributes(dir) & FileAttributes.ReparsePoint) != 0) continue;
                string owner = Path.Combine(dir, ".mlcourse-runtime");
                if (!File.Exists(owner) || File.ReadAllText(owner) != rec.InstallId) continue;
                if (Directory.Exists(Path.Combine(dir,"progress")) || Directory.Exists(Path.Combine(dir,"projects")))
                {
                    log("Каталог с данными пользователя сохранён — " + dir);
                    continue;
                }
                if (!DeleteDir(dir, log)) return false;
            }
            if (rec.RegisteredArp) RemoveArp(rec.AllUsers, rec.ArpKeyName, rec.ProgramDir, log);
            foreach (string link in rec.Shortcuts)
                if (OwnedLink(link, rec)) TryDelete(link, log);
            if (!string.IsNullOrEmpty(rec.StartMenuDir) && Directory.Exists(rec.StartMenuDir)
                && Path.GetFileName(rec.StartMenuDir)=="MLCourse" && !Directory.EnumerateFileSystemEntries(rec.StartMenuDir).Any())
                Directory.Delete(rec.StartMenuDir);
            foreach (string file in new[] {"launcher.exe","uninstall.exe","mlcourse.ico","MLCourse-current.txt",InstallRecord.FileName})
            {
                string path=Path.Combine(rec.ProgramDir, file);
                for (int i=0;File.Exists(path);i++)
                {
                    try { File.Delete(path); }
                    catch (IOException) { if (i>=40) return false; System.Threading.Thread.Sleep(125); }
                }
            }
            if (!Directory.EnumerateFileSystemEntries(rec.ProgramDir).Any()) Directory.Delete(rec.ProgramDir);
            return true;
        }

        public static bool OwnedLink(string link, InstallRecord rec)
        {
            if (!File.Exists(link) || !(Path.GetFileName(link).StartsWith("MLCourse — ") || Path.GetFileName(link).StartsWith("ML Course — ")) ||
                !link.EndsWith(".lnk",StringComparison.OrdinalIgnoreCase)) return false;
            Type type = Type.GetTypeFromProgID("WScript.Shell");
            object shell = Activator.CreateInstance(type);
            object shortcut = type.InvokeMember("CreateShortcut",System.Reflection.BindingFlags.InvokeMethod,null,shell,new object[]{link});
            string target = (string)shortcut.GetType().InvokeMember("TargetPath",System.Reflection.BindingFlags.GetProperty,null,shortcut,null);
            return SameDirectory(target,rec.LauncherExe) || SameDirectory(target,rec.UninstallExe);
        }

        public static void RemoveArp(bool allUsers, string keyName, string installDir, Action<string> log)
        {
            try
            {
                RegistryKey root = allUsers ? Registry.LocalMachine : Registry.CurrentUser;
                string path = ArpPathFor(keyName);
                using (var k = root.OpenSubKey(path))
                {
                    if (k == null) return;
                    string registeredDir = Convert.ToString(k.GetValue("InstallLocation"));
                    if (string.IsNullOrWhiteSpace(registeredDir) || !SameDirectory(registeredDir, installDir))
                    {
                        if (log != null) log("Запись «Программы и компоненты» сохранена: она не указывает на " + installDir);
                        return;
                    }
                }
                root.DeleteSubKeyTree(path, false);
                if (log != null) log("Удалена запись в «Программах и компонентах»");
            }
            catch (Exception e)
            {
                if (log != null) log("Не удалось удалить запись реестра: " + e.Message);
            }
        }

        public const string ArpPath = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\" + InstallRecord.DefaultArpKeyName;

        public static string ArpPathFor(string keyName)
        {
            if (keyName != InstallRecord.DefaultArpKeyName) throw new ArgumentException("Недопустимое имя ключа ARP", "keyName");
            return @"Software\Microsoft\Windows\CurrentVersion\Uninstall\" + keyName;
        }

        public static bool IsValidArpKeyName(string keyName)
        {
            if (string.IsNullOrWhiteSpace(keyName) || keyName.Length > 80) return false;
            return keyName.All(c => char.IsLetterOrDigit(c) || c == '-' || c == '_' || c == '.');
        }

        static bool SameDirectory(string left, string right)
        {
            if (string.IsNullOrWhiteSpace(left) || string.IsNullOrWhiteSpace(right)) return false;
            try
            {
                string a = Path.GetFullPath(left), b = Path.GetFullPath(right);
                string rootA = Path.GetPathRoot(a), rootB = Path.GetPathRoot(b);
                while (a.Length > rootA.Length && (a.EndsWith("\\") || a.EndsWith("/"))) a = a.Substring(0, a.Length - 1);
                while (b.Length > rootB.Length && (b.EndsWith("\\") || b.EndsWith("/"))) b = b.Substring(0, b.Length - 1);
                return string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
            }
            catch (Exception) { return false; }
        }

        public static bool DeleteDir(string dir, Action<string> log)
        {
            const int attempts = 30;
            const int delayMs = 500;
            string installRecord = Path.Combine(dir, ".mlcourse-runtime");
            bool preserveInstallRecord = File.Exists(installRecord);
            for (int attempt = 0; attempt < attempts; attempt++)
            {
                try
                {
                    if (!Directory.Exists(dir)) return true;
                    if ((File.GetAttributes(dir) & FileAttributes.ReparsePoint) != 0)
                        throw new IOException("Отказ рекурсивно удалять каталог установки, являющийся ссылкой/junction: " + dir);
                    var failures = new System.Collections.Generic.List<Exception>();
                    DeleteContents(dir, preserveInstallRecord ? installRecord : null, failures);
                    if (failures.Count > 0) throw new IOException(failures[0].Message);
                    if (preserveInstallRecord && File.Exists(installRecord))
                    {
                        File.SetAttributes(installRecord, FileAttributes.Normal);
                        File.Delete(installRecord);
                    }
                    Directory.Delete(dir, false);
                    return !Directory.Exists(dir);
                }
                catch (Exception e)
                {
                    if (attempt == attempts - 1 && log != null) log("Не удалось удалить " + dir + ": " + e.Message);
                    if (attempt < attempts - 1) System.Threading.Thread.Sleep(delayMs);
                }
            }
            return !Directory.Exists(dir);
        }

        static void DeleteContents(string dir, string preservedFile, System.Collections.Generic.List<Exception> failures)
        {
            foreach (string file in Directory.GetFiles(dir))
            {
                if (preservedFile != null && string.Equals(Path.GetFullPath(file),
                        Path.GetFullPath(preservedFile), StringComparison.OrdinalIgnoreCase))
                    continue;
                try
                {
                    if ((File.GetAttributes(file) & FileAttributes.ReparsePoint) == 0)
                        File.SetAttributes(file, FileAttributes.Normal);
                    File.Delete(file);
                }
                catch (Exception e) { failures.Add(e); }
            }
            foreach (string subdir in Directory.GetDirectories(dir))
            {
                try
                {
                    FileAttributes attributes = File.GetAttributes(subdir);
                    if ((attributes & FileAttributes.ReparsePoint) == 0)
                        DeleteContents(subdir, preservedFile, failures);
                    Directory.Delete(subdir, false);
                }
                catch (Exception e) { failures.Add(e); }
            }
        }

        static void TryDelete(string file, Action<string> log)
        {
            try
            {
                if (File.Exists(file)) File.Delete(file);
            }
            catch (Exception e)
            {
                if (log != null) log("Не удалось удалить " + file + ": " + e.Message);
            }
        }

    }
}
