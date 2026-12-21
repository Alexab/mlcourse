using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using Microsoft.Win32;

namespace MLCourse.Setup
{
    internal static class Engine
    {
        public static bool Absolute(string path)
        {
            return !string.IsNullOrWhiteSpace(path) && Path.IsPathRooted(path) &&
                (Path.GetPathRoot(path).Length>=3 || path.StartsWith(@"\\"));
        }

        public static bool SameDirectory(string a,string b)
        {
            return !string.IsNullOrEmpty(a) && !string.IsNullOrEmpty(b) &&
                string.Equals(Path.GetFullPath(a).TrimEnd('\\','/'),Path.GetFullPath(b).TrimEnd('\\','/'),StringComparison.OrdinalIgnoreCase);
        }

        public static bool Nested(string child,string parent)
        {
            return SameDirectory(child,parent) || Path.GetFullPath(child).StartsWith(
                Path.GetFullPath(parent).TrimEnd('\\','/')+"\\",StringComparison.OrdinalIgnoreCase);
        }

        static string Hash(string file)
        {
            using(var f=File.OpenRead(file))
            using(var sha=SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant();
        }

        static void Extract(string dir,bool own,CancellationToken cancel)
        {
            using(var data=Assembly.GetExecutingAssembly().GetManifestResourceStream("Payload"))
            using(var zip=new ZipArchive(data,ZipArchiveMode.Read))
                foreach(var entry in zip.Entries)
                {
                    cancel.ThrowIfCancellationRequested();
                    if (!own && entry.FullName.StartsWith("python/")) continue;
                    string target=Path.GetFullPath(Path.Combine(dir,entry.FullName));
                    if (!Nested(target,dir)) throw new InvalidDataException("Проверьте комплект установки.");
                    Directory.CreateDirectory(Path.GetDirectoryName(target));
                    entry.ExtractToFile(target);
                }
        }

        static void Python(string exe,string dir,Log log,CancellationToken cancel,params string[] args)
        {
            var a=new List<string>{"-I","-X","utf8"};
            a.AddRange(args);
            int rc=Proc.Run(exe,a,dir,log.Write,pythonForEnv:exe,
                extraEnvironment:new Dictionary<string,string>{{"PIP_CONFIG_FILE","NUL"}},cancellation:cancel);
            if (rc!=0) throw new InvalidOperationException("Не удалось выполнить "+string.Join(" ",args.Take(2))+
                " (код "+rc+"). Сведения о проверке и пакетах есть в журнале.");
        }

        // Re-use only exact wheels from the locked release. The last pip install
        // is always offline, even for the Lite variant.
        static void Wheels(Session s,InstallRecord old,InstallRecord r,CancellationToken cancel)
        {
            string dir=r.RuntimeDir;
            string wheels=Path.Combine(dir,"wheels");
            Directory.CreateDirectory(wheels);
            var locations=new List<string>{wheels};
            if (s.IsLite)
            {
                if (!string.IsNullOrEmpty(s.Options.Source)) locations.Add(Path.GetFullPath(s.Options.Source));
                if (old!=null) locations.Add(Path.Combine(old.RuntimeDir,"wheels"));
                locations.Add(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MLCourse","wheels"));
            }
            var entries=File.ReadAllLines(Path.Combine(dir,"wheels.sha256"));
            int remaining=0;
            foreach(string entry in entries)
            {
                cancel.ThrowIfCancellationRequested();
                string hash=entry.Substring(0,64), name=entry.Substring(66);
                string source=locations.Select(x=>Path.Combine(x,name)).FirstOrDefault(f=>File.Exists(f) && Hash(f)==hash);
                if (source==null) { remaining++; continue; }
                if (!SameDirectory(source,Path.Combine(wheels,name))) File.Copy(source,Path.Combine(wheels,name),true);
            }
            s.Log.Write("Проверено локальных пакетов по SHA-256 — "+(entries.Length-remaining)+" из "+entries.Length);
            if (remaining==0) return;
            if (!s.IsLite) throw new InvalidDataException("Комплект Offline неполный или повреждён.");
            Python(r.Python,dir,s.Log,cancel,"-m","pip","--isolated","--disable-pip-version-check","download",
                "--dest","wheels","--only-binary=:all:","--require-hashes","--no-input",
                "--index-url","https://pypi.org/simple","-r","requirements.lock");
            foreach(string entry in entries)
            {
                string name=entry.Substring(66);
                string path=Path.Combine(wheels,name);
                if (!File.Exists(path) || Hash(path)!=entry.Substring(0,64))
                    throw new InvalidDataException("Проверка SHA-256 не пройдена. "+name);
                try
                {
                    string cache=locations.Last();
                    Directory.CreateDirectory(cache);
                    File.Copy(path,Path.Combine(cache,name),true);
                }
                catch(IOException) { }
                catch(UnauthorizedAccessException) { }
            }
        }

        public static InstallRecord Install(Session s,InstallPlan p,Action<int,string> progress,CancellationToken cancel)
        {
            string root=p.ProgramDir;
            bool newRoot=!Directory.Exists(root);
            Directory.CreateDirectory(root);
            InstallSwitch.Recover(root);
            var old=InstallRecord.Detect(root);
            var r=new InstallRecord {
                ProgramDir=root,Version=BuildVersion.Text,Mode=p.OwnPython?"own":"existing",
                BasePython=p.OwnPython?"":p.Existing.Exe,AllUsers=p.AllUsers,UserDir=p.UserDir??"",
                DesktopMain=p.DesktopMain,DesktopLearn=p.DesktopLearn,RegisteredArp=p.RegisterArp,
                RuntimeId="app-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,5),
                InstalledAt=DateTime.UtcNow.ToString("o")
            };
            if (old!=null && !old.Legacy) r.InstallId=old.InstallId;
            string dir=r.RuntimeDir=Path.Combine(root,r.RuntimeId);
            r.Python=Path.Combine(dir,p.OwnPython?@"python\python.exe":@"venv\Scripts\python.exe");
            r.StartMenuDir=s.Options.LocalLinks? Path.Combine(dir,"Меню") : p.StartMenuOverride??
                Path.Combine(Environment.GetFolderPath(p.AllUsers?Environment.SpecialFolder.CommonPrograms:Environment.SpecialFolder.Programs),"MLCourse");
            Action<int,string> stage=(n,t)=>{cancel.ThrowIfCancellationRequested();s.Log.Write(t);progress(n,t);};
            bool active=false;
            if (Directory.Exists(dir)) throw new IOException("Повтор имени каталога версии.");
            Directory.CreateDirectory(dir);
            try
            {
                var drive=new DriveInfo(Path.GetPathRoot(dir));
                if (drive.AvailableFreeSpace<1024L*1024*1024)
                    throw new IOException("Для подготовки новой версии необходимо не менее 1 ГиБ.");
                File.WriteAllText(Path.Combine(dir,".mlcourse-runtime"),r.InstallId);
                stage(5,"Распаковка ML Course "+r.Version);
                Extract(dir,p.OwnPython,cancel);
                r.LockSha256=Hash(Path.Combine(dir,"requirements.lock"));
                if (!p.OwnPython)
                {
                    stage(15,"Создание отдельного окружения Python 3.13");
                    Python(r.BasePython,dir,s.Log,cancel,"-m","venv","venv");
                }
                stage(20,"Подготовка pip в окружении курса");
                Python(r.Python,dir,s.Log,cancel,"-c",
                    "import importlib.util; importlib.util.find_spec('pip') or importlib.import_module('ensurepip').bootstrap(default_pip=True)");
                Python(r.Python,dir,s.Log,cancel,"-m","pip","--version");
                stage(24,s.IsLite?"Проверка кэша и загрузка недостающих пакетов":"Проверка пакетов Offline");
                Wheels(s,old,r,cancel);
                stage(42,"Установка зависимостей без обращения к сети");
                Python(r.Python,dir,s.Log,cancel,"-m","pip","--isolated","--disable-pip-version-check","--no-cache-dir",
                    "install","--no-compile","--no-input","--only-binary=:all:","--no-index","--find-links","wheels","--require-hashes","-r","requirements.lock");
                stage(70,"Установка локального пакета курса через pip");
                Python(r.Python,dir,s.Log,cancel,"-m","pip","--isolated","--disable-pip-version-check","install",
                    "--no-compile","--no-deps","--no-index",Path.Combine(dir,"mlcourse-"+BuildVersion.Text+"-py3-none-any.whl"));
                stage(79,"Проверка Python, данных и учебных моделей");
                Python(r.Python,dir,s.Log,cancel,"-m","pip","--isolated","--disable-pip-version-check","check");
                Python(r.Python,dir,s.Log,cancel,"-c",
                    "from importlib.metadata import version; import mlcourse,sys; sys.exit(0 if version('mlcourse') == mlcourse.__version__ == sys.argv[1] else 1)",BuildVersion.Text);
                Python(r.Python,dir,s.Log,cancel,"-m","mlcourse","doctor");
                Python(r.Python,dir,s.Log,cancel,"-c","from mlcourse.courseware import model; print(model('01.01').evaluate({})['title']); import matplotlib");
                r.LastValidation=DateTime.UtcNow.ToString("o");
                stage(93,"Сохранение работы и завершение ML Course");
                using (var guard=new Mutex(false,@"Local\MLCourse-Switch-"+r.InstallId))
                {
                    try { if (!guard.WaitOne(3000)) throw new UpdateBlocked("Идёт другое обновление.",9); }
                    catch(AbandonedMutexException) { }
                    try
                    {
                        UpdateSession.Stop(old,s.Options.Quiet || s.Options.Passive,cancel,s.Log.Write);
                        progress(96,"Переключение запуска и ярлыков");
                        Switch(s,r,old);
                    }
                    finally { guard.ReleaseMutex(); }
                }
                active=true;
                if (p.ResetProgress)
                {
                    try
                    {
                        Python(r.Python,dir,s.Log,CancellationToken.None,"-c",
                            "from mlcourse.storage import Store; import sys; print(Store(sys.argv[1]).reset())",r.ResolveUserDir());
                        p.ResetMessage="Прогресс сброшен. Копия базы сохранена в backups.";
                    }
                    catch(Exception) { p.ResetMessage="Сброс не подтверждён. Проверьте журнал и резервные копии."; }
                }
                s.Log.Write("Установлен ML Course "+r.Version+" в "+dir);
                try { File.Copy(s.Log.Path,Path.Combine(dir,"install.log"),true); } catch (IOException) { }
                progress(100,"Готово");
                return r;
            }
            finally
            {
                if (!active && !Directory.Exists(Path.Combine(root,".install-switch")))
                {
                    Uninstaller.DeleteDir(dir,s.Log.Write);
                    if (newRoot && !Directory.EnumerateFileSystemEntries(root).Any()) Directory.Delete(root);
                }
            }
        }

        static void Switch(Session s,InstallRecord r,InstallRecord old)
        {
            var tx=new InstallSwitch(r.ProgramDir);
            try
            {
                foreach(string file in new[]{"launcher.exe","uninstall.exe","mlcourse.ico"})
                {
                    string path=Path.Combine(r.ProgramDir,file);
                    tx.TrackFile(path);
                    File.Copy(Path.Combine(r.RuntimeDir,file=="uninstall.exe"?"launcher.exe":file),path,true);
                }
                if (old!=null && !old.Legacy)
                    foreach(string path in old.Shortcuts)
                        if (Uninstaller.OwnedLink(path,old)) { tx.TrackFile(path); File.Delete(path); }
                Link(tx,r,r.StartMenuDir,"интерактивный курс","learn");
                Link(tx,r,r.StartMenuDir,"демонстрации преподавателя","demo");
                Link(tx,r,r.StartMenuDir,"консоль Python","console");
                Link(tx,r,r.StartMenuDir,"документация","docs");
                Link(tx,r,r.StartMenuDir,"диагностика","doctor");
                Link(tx,r,r.StartMenuDir,"удаление","uninstall");
                string desktop=s.Options.LocalLinks?Path.Combine(r.RuntimeDir,"Рабочий стол"):
                    Environment.GetFolderPath(r.AllUsers?Environment.SpecialFolder.CommonDesktopDirectory:Environment.SpecialFolder.DesktopDirectory);
                if (r.DesktopLearn) Link(tx,r,desktop,"интерактивный курс","learn");
                if (r.DesktopMain) Link(tx,r,desktop,"демонстрации преподавателя","demo");
                if (r.RegisteredArp)
                {
                    tx.TrackRegistry(r);
                    using(var key=(r.AllUsers?Registry.LocalMachine:Registry.CurrentUser).CreateSubKey(Uninstaller.ArpPath))
                    {
                        key.SetValue("DisplayName","ML Course — Машинное обучение");
                        key.SetValue("DisplayVersion",r.Version);
                        key.SetValue("InstallLocation",r.ProgramDir);
                        key.SetValue("DisplayIcon",r.LauncherExe+",0");
                        key.SetValue("UninstallString",Proc.Quote(r.UninstallExe));
                        key.SetValue("QuietUninstallString",Proc.Quote(r.UninstallExe)+" /quiet");
                        key.SetValue("NoModify",1,RegistryValueKind.DWord);
                        key.SetValue("NoRepair",1,RegistryValueKind.DWord);
                    }
                }
                string pointer=Path.Combine(r.ProgramDir,"MLCourse-current.txt");
                tx.TrackFile(pointer);
                File.WriteAllText(pointer,r.RuntimeDir,Encoding.UTF8);
                tx.TrackFile(InstallRecord.PathIn(r.ProgramDir));
                r.Save();
                if (InstallRecord.Load(r.ProgramDir)==null) throw new IOException("Не удалось проверить install.json.");
                tx.Commit();
            }
            catch { tx.Rollback(); throw; }
        }

        static void Link(InstallSwitch tx,InstallRecord r,string dir,string name,string command)
        {
            Directory.CreateDirectory(dir);
            string link=Path.Combine(dir,"ML Course — "+name+".lnk");
            tx.TrackFile(link);
            Type type=Type.GetTypeFromProgID("WScript.Shell");
            object shell=Activator.CreateInstance(type);
            object item=type.InvokeMember("CreateShortcut",BindingFlags.InvokeMethod,null,shell,new object[]{link});
            Action<string,string> set=(k,v)=>item.GetType().InvokeMember(k,BindingFlags.SetProperty,null,item,new object[]{v});
            set("TargetPath",command=="uninstall"?r.UninstallExe:r.LauncherExe);
            set("Arguments",command=="uninstall"?"":command);
            set("WorkingDirectory",r.ProgramDir);
            set("IconLocation",Path.Combine(r.ProgramDir,"mlcourse.ico")+",0");
            item.GetType().InvokeMember("Save",BindingFlags.InvokeMethod,null,item,null);
            r.Shortcuts.Add(link);
        }
    }
}
