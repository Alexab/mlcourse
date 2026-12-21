using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Web.Script.Serialization;

namespace MLCourse.Setup
{
    /// <summary>Active runtime pointer and installation metadata, stored beside the launcher.</summary>
    internal sealed class InstallRecord
    {
        public const string FileName = "install.json";
        public const int CurrentSchemaVersion = 2;
        public const string DefaultArpKeyName = "MLCourse";

        public int SchemaVersion = CurrentSchemaVersion;
        public string InstallId = Guid.NewGuid().ToString("N");
        public string Version = "";
        public string BuildId = "";
        public bool UpdateProtocol = true;
        public string Mode = "own";              // own | existing
        public string ProgramDir = "";
        public string RuntimeId = "";
        public string RuntimeDir = "";
        public string Python = "";               // interpreter inside the active runtime
        public string BasePython = "";
        public string LockSha256 = "";
        public string UserDir = "";              // blank means Documents\MLCourse for each launching user
        public string UserDataPolicy = "preserve";
        public bool AllUsers;
        public bool RegisteredArp;
        public string ArpKeyName = DefaultArpKeyName;
        public string StartMenuDir = "";
        public bool DesktopMain;
        public bool DesktopLearn;
        public List<string> Shortcuts = new List<string>();
        public string InstalledAt = "";
        public string LastValidation = "";

        public static string PathIn(string programDir) { return Path.Combine(programDir, FileName); }

        public string LauncherExe { get { return Path.Combine(ProgramDir, "launcher.exe"); } }
        public string UninstallExe { get { return Path.Combine(ProgramDir, "uninstall.exe"); } }

        public InstallRecord Copy()
        {
            var copy = (InstallRecord)MemberwiseClone();
            copy.Shortcuts = new List<string>(Shortcuts ?? new List<string>());
            return copy;
        }

        public void Save()
        {
            Directory.CreateDirectory(ProgramDir);
            var d = new Dictionary<string, object>
            {
                { "product", "MLCourse" }, { "schema_version", CurrentSchemaVersion }, { "install_id", InstallId },
                { "update_protocol", UpdateProtocol }, { "product_version", Version }, { "build_id", BuildId },
                { "program_dir", ProgramDir }, { "active_runtime", RuntimeId },
                { "runtime_dir", RuntimeDir }, { "python_mode", Mode }, { "python_exe", Python },
                { "lock_sha256", LockSha256 }, { "user_data_policy", UserDataPolicy },
                { "registered_arp", RegisteredArp }, { "arp_key", ArpKeyName },
                { "start_menu_dir", StartMenuDir }, { "desktop_main", DesktopMain },
                { "desktop_learn", DesktopLearn }, { "shortcuts", Shortcuts },
                { "installed_at", InstalledAt }, { "last_validation", LastValidation },
            };
            d["user_dir"] = UserDir;
            d["all_users"] = AllUsers;
            d["base_python"] = BasePython;
            string json = Json.Pretty(new JavaScriptSerializer().Serialize(d));
            string target = PathIn(ProgramDir);
            string temp = target + "." + Guid.NewGuid().ToString("N") + ".tmp";
            File.WriteAllText(temp, json, new UTF8Encoding(false));
            if (File.Exists(target))
            {
                string backup = target + ".bak";
                try { File.Replace(temp, target, backup, true); }
                finally { try { if (File.Exists(backup)) File.Delete(backup); } catch (IOException) { } }
            }
            else File.Move(temp, target);
        }

        public static InstallRecord Load(string programDir)
        {
            string path = PathIn(programDir);
            if (!File.Exists(path)) return null;
            try
            {
                var d = Json.Parse(File.ReadAllText(path, Encoding.UTF8));
                if (Json.Str(d, "product") != "MLCourse") return null;
                string fullDir = Path.GetFullPath(programDir);
                string recordedDir = Json.Str(d, "program_dir");
                string runtimeDir = Json.Str(d, "runtime_dir");
                string python = Json.Str(d, "python_exe", Json.Str(d, "python"));
                if (string.IsNullOrWhiteSpace(recordedDir) || !SameDirectory(recordedDir, fullDir) ||
                    string.IsNullOrWhiteSpace(python) || !IsWithin(fullDir, python)) return null;
                if (string.IsNullOrWhiteSpace(runtimeDir) ||
                    !SameDirectory(Path.GetDirectoryName(runtimeDir), fullDir) ||
                    !System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(runtimeDir), @"^app-\d{8}-\d{6}-[a-f0-9]{5}$") ||
                    !IsWithin(runtimeDir, python)) return null;
                if (!IsWithin(fullDir, runtimeDir)) return null;

                var r = new InstallRecord
                {
                    SchemaVersion = (int)Json.Long(d, "schema_version"),
                    InstallId = Json.Str(d, "install_id", Guid.NewGuid().ToString("N")),
                    Version = Json.Str(d, "product_version", Json.Str(d, "version")),
                    BuildId = Json.Str(d, "build_id"),
                    UpdateProtocol = Json.Bool(d, "update_protocol"),
                    Mode = Json.Str(d, "python_mode", Json.Str(d, "mode", "own")),
                    ProgramDir = fullDir,
                    RuntimeId = Json.Str(d, "active_runtime"),
                    RuntimeDir = Path.GetFullPath(runtimeDir),
                    Python = Path.GetFullPath(python),
                    BasePython = Json.Str(d, "base_python"),
                    LockSha256 = Json.Str(d, "lock_sha256"),
                    UserDir = Json.Str(d, "user_dir"),
                    UserDataPolicy = Json.Str(d, "user_data_policy", "preserve"),
                    AllUsers = Json.Bool(d, "all_users"),
                    RegisteredArp = Json.Bool(d, "registered_arp"),
                    ArpKeyName = Json.Str(d, "arp_key", Json.Str(d, "arp_key_name", DefaultArpKeyName)),
                    StartMenuDir = Json.Str(d, "start_menu_dir"),
                    DesktopMain = Json.Bool(d, "desktop_main"),
                    DesktopLearn = Json.Bool(d, "desktop_learn"),
                    InstalledAt = Json.Str(d, "installed_at"),
                    LastValidation = Json.Str(d, "last_validation"),
                };
                r.Shortcuts = Json.Strings(d, "shortcuts");
                return r;
            }
            catch (Exception) { return null; }
        }

        static bool IsWithin(string root, string path)
        {
            string fullRoot = Path.GetFullPath(root).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
            string fullPath = Path.GetFullPath(path);
            return SameDirectory(fullRoot, fullPath) || fullPath.StartsWith(fullRoot + Path.DirectorySeparatorChar,
                StringComparison.OrdinalIgnoreCase);
        }

        static bool SameDirectory(string left, string right)
        {
            if (string.IsNullOrWhiteSpace(left) || string.IsNullOrWhiteSpace(right)) return false;
            try { return string.Equals(Path.GetFullPath(left).TrimEnd('\\', '/'),
                Path.GetFullPath(right).TrimEnd('\\', '/'), StringComparison.OrdinalIgnoreCase); }
            catch (Exception) { return false; }
        }

        public bool Legacy;
        public static InstallRecord Detect(string dir)
        {
            var current = Load(dir);
            if (current != null || File.Exists(PathIn(dir))) return current;
            string marker = Path.Combine(dir, "MLCourse-current.txt");
            if (!File.Exists(marker)) return null;
            string active = Path.GetFullPath(File.ReadAllText(marker, Encoding.UTF8).Trim());
            if (!SameDirectory(Path.GetDirectoryName(active), dir) ||
                !System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(active), @"^app-\d{8}-\d{6}-[a-f0-9]{5}$") ||
                !Directory.Exists(active) || !File.Exists(Path.Combine(active, "requirements.lock"))) return null;
            var wheel = Array.Find(Directory.GetFiles(active, "mlcourse-*.whl"), x=>true);
            if (wheel == null) return null;
            return new InstallRecord { Legacy = true, Version = Path.GetFileName(wheel).Split('-')[1],
                ProgramDir = Path.GetFullPath(dir), RuntimeDir = active, RuntimeId = Path.GetFileName(active),
                Python = Path.Combine(active, "python", "python.exe") };
        }

        public string ResolveUserDir()
        {
            if (!string.IsNullOrWhiteSpace(UserDir)) return Path.GetFullPath(UserDir);
            return DefaultUserDir();
        }

        public static string DefaultUserDir()
        {
            return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "MLCourse");
        }
    }

    /// <summary>Small JSON helpers for JavaScriptSerializer's dictionary representation.</summary>
    internal static class Json
    {
        public static string Str(IDictionary<string, object> d, string key, string def = "")
        {
            object v;
            return d != null && d.TryGetValue(key, out v) && v != null ? Convert.ToString(v) : def;
        }
        public static bool Bool(IDictionary<string, object> d, string key)
        {
            object v;
            return d != null && d.TryGetValue(key, out v) && v is bool && (bool)v;
        }
        public static long Long(IDictionary<string, object> d, string key)
        {
            object v;
            return d != null && d.TryGetValue(key, out v) && v != null ? Convert.ToInt64(v) : 0;
        }
        public static IDictionary<string, object> Obj(IDictionary<string, object> d, string key)
        {
            object v;
            return d != null && d.TryGetValue(key, out v) ? v as IDictionary<string, object> : null;
        }
        public static List<IDictionary<string, object>> List(IDictionary<string, object> d, string key)
        {
            var result = new List<IDictionary<string, object>>(); object v;
            if (d != null && d.TryGetValue(key, out v) && v is System.Collections.ArrayList)
                foreach (var item in (System.Collections.ArrayList)v)
                    if (item is IDictionary<string, object>) result.Add((IDictionary<string, object>)item);
            return result;
        }
        public static List<string> Strings(IDictionary<string, object> d, string key)
        {
            var result = new List<string>(); object v;
            if (d != null && d.TryGetValue(key, out v) && v is System.Collections.ArrayList)
                foreach (var item in (System.Collections.ArrayList)v) result.Add(Convert.ToString(item));
            return result;
        }
        public static IDictionary<string, object> Parse(string text)
        {
            return new JavaScriptSerializer { MaxJsonLength = int.MaxValue }
                .Deserialize<Dictionary<string, object>>(text);
        }
        public static string Pretty(string json)
        {
            var sb = new StringBuilder(); int indent = 0; bool inString = false;
            for (int i = 0; i < json.Length; i++)
            {
                char c = json[i];
                if (c == '"' && (i == 0 || json[i - 1] != '\\')) inString = !inString;
                if (inString) { sb.Append(c); continue; }
                switch (c)
                {
                    case '{': case '[': sb.Append(c).Append('\n').Append(' ', ++indent * 2); break;
                    case '}': case ']': sb.Append('\n').Append(' ', --indent * 2).Append(c); break;
                    case ',': sb.Append(c).Append('\n').Append(' ', indent * 2); break;
                    case ':': sb.Append(": "); break;
                    default: sb.Append(c); break;
                }
            }
            return sb + "\n";
        }
    }
}
