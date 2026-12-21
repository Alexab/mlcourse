using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace MLCourse.Setup
{
    internal static class Program
    {
        public const string Title="Установка ML Course";

        [DllImport("user32.dll")]
        static extern bool SetProcessDpiAwarenessContext(IntPtr context);

        [DllImport("user32.dll")]
        static extern bool SetProcessDPIAware();

        static void ConfigureDpi()
        {
            // Do not reload the downloaded EXE in a second AppDomain. Framework
            // LoadFrom rejects an Internet-zone assembly before the wizard opens.
            try
            {
                var perMonitorV2 = new IntPtr(-4);
                if (SetProcessDpiAwarenessContext(perMonitorV2)) return;
            }
            catch (EntryPointNotFoundException) { } // Windows before 10 version 1703
            SetProcessDPIAware();
        }

        [STAThread]
        static int Main(string[] args)
        {
            Options options=Options.Parse(args);
            Session s=null;
            try
            {
                AppContext.SetSwitch("Switch.System.IO.BlockLongPaths",false);
                s=new Session(options);
                ConfigureDpi();
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                if (options.Errors.Count!=0)
                {
                    if (!options.Quiet) MessageBox.Show(options.Errors[0]=="help"?Options.Help:string.Join("\n", options.Errors),Title);
                    s.Log.Write(string.Join("\n",options.Errors));
                    return ExitCodes.BadArgs;
                }
                // /local-links is an isolated deployment, never an implicit update
                // of a registered user installation or the user's desktop.
                if (options.LocalLinks && string.IsNullOrEmpty(options.Dir))
                    throw new ArgumentException("Для /local-links требуется явный каталог /dir.");
                using (var mutex = new Mutex(false,@"Local\MLCourse-Setup"))
                {
                    bool acquired;
                    try { acquired=mutex.WaitOne(0); }
                    catch (AbandonedMutexException) { acquired=true; }
                    if (!acquired)
                    {
                        const string message="Установщик ML Course уже открыт. Вернитесь в его окно или дождитесь завершения установки.";
                        s.Log.Write(message);
                        if (!options.Quiet && !options.Passive)
                            MessageBox.Show(message,Title,MessageBoxButtons.OK,MessageBoxIcon.Information);
                        return ExitCodes.Busy;
                    }
                    if (!options.Quiet && !options.Passive)
                    {
                        using(var wizard=new WizardForm(s)) { Application.Run(wizard); return wizard.ExitCode; }
                    }
                    s.Analyze();
                    if (options.Action=="uninstall") return s.Remove(!options.Quiet);
                    string error;
                    var plan=s.PlanFromOptions(out error);
                    if (plan==null) throw new InvalidOperationException(error);
                    if (s.NeedsElevation(plan)) return ExitCodes.NeedAdmin;
                    if (options.Passive && !options.Quiet)
                    {
                        using(var wizard=new WizardForm(s)) { Application.Run(wizard); return wizard.ExitCode; }
                    }
                    s.Install(plan,(pct,text)=>{},CancellationToken.None);
                    return ExitCodes.Ok;
                }
            }
            catch(UpdateBlocked e) { s.Log.Write(e.Message);return e.Code; }
            catch(Exception e)
            {
                if (s!=null) s.Log.Write(e.ToString());
                string message=e.Message;
                if (s!=null && s.Log.Path!=null) message+="\nЖурнал установки: "+s.Log.Path;
                if (!options.Quiet) MessageBox.Show(message,Title,MessageBoxButtons.OK,MessageBoxIcon.Error);
                return ExitCodes.Error;
            }
        }
    }

    internal sealed class InstallPlan
    {
        public bool OwnPython,AllUsers,DesktopMain,DesktopLearn,RegisterArp,Quiet,ResetProgress;
        public string ProgramDir,UserDir,StartMenuOverride,ArpKeyName,ResetMessage;
        public PythonInfo Existing;
        public static string DefaultProgramDir(bool everyone)
        {
            return everyone ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"MLCourse")
                : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","MLCourse");
        }
    }

    internal sealed class Session
    {
        public readonly Options Options;
        public readonly Log Log;
        public readonly bool IsLite;
        public SystemReport Report;
        public InstallRecord Installed;

        public Session(Options o)
        {
            Options=o;
            IsLite=Assembly.GetExecutingAssembly().GetManifestResourceInfo("Lite")!=null;
            Log=new Log(Path.GetFullPath(o.LogFile??Path.Combine(Path.GetTempPath(),"MLCourseSetup-"+Guid.NewGuid().ToString("N")+".log")));
        }

        static string RegisteredDir(bool all)
        {
            var hive=all?Registry.LocalMachine:Registry.CurrentUser;
            using(var key=hive.OpenSubKey(Uninstaller.ArpPath))
                return key==null?null:Convert.ToString(key.GetValue("InstallLocation"));
        }

        public void Analyze()
        {
            Report=new SystemReport();
            bool all=Options.AllUsers;
            string dir=Options.Dir??RegisteredDir(all)??InstallPlan.DefaultProgramDir(all);
            if (!Engine.Absolute(dir)) throw new ArgumentException("Нужен абсолютный путь к программе.");
            if (!all) InstallSwitch.Recover(dir);
            Report.Existing=InstallRecord.Detect(dir);
            if (Report.Existing==null && Options.Dir==null && !all)
                Report.Existing=InstallRecord.Detect(RegisteredDir(true)??InstallPlan.DefaultProgramDir(true));
            var previous=Report.Existing;
            if (previous!=null) Log.Write("Найдена версия "+previous.Version+" в "+previous.ProgramDir);
            var selected=Options.Python??(previous==null?null:previous.BasePython);
            Report.Found=(all || Options.Action=="uninstall" ||
                (Options.Quiet && (Options.Mode??(previous==null?"own":previous.Mode))=="own"))
                ?new System.Collections.Generic.List<PythonInfo>():Analysis.Detect(selected,Log.Write);
        }

        public bool NeedsElevation(InstallPlan p)
        {
            return p.AllUsers && !new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator);
        }

        public InstallPlan PlanFromOptions(out string error)
        {
            var o=Options;
            var old=Report.Existing;
            var plan=new InstallPlan {
                ProgramDir=o.Dir??(old==null?InstallPlan.DefaultProgramDir(o.AllUsers):old.ProgramDir),
                UserDir=o.UserDir??(old==null?null:old.UserDir),
                AllUsers=o.AllUsersSpecified?o.AllUsers:old!=null && old.AllUsers,
                OwnPython=(o.Mode??(old==null?"own":old.Mode))=="own",
                DesktopMain=o.DesktopMainSpecified?o.DesktopMain:old!=null && old.DesktopMain,
                DesktopLearn=o.DesktopLearnSpecified?o.DesktopLearn:old!=null && old.DesktopLearn,
                StartMenuOverride=o.StartMenu,ArpKeyName=o.ArpKeyName,RegisterArp=!o.NoArp,Quiet=o.Quiet
            };
            if (!plan.OwnPython)
            {
                var wanted=o.Python??(old==null?null:old.BasePython);
                plan.Existing=Report.SuitablePythons.FirstOrDefault(p=>string.IsNullOrEmpty(wanted)||Engine.SameDirectory(p.Exe,wanted));
            }
            error=ValidateAction(plan);
            return error==null?plan:null;
        }

        public string ValidateAction(InstallPlan p)
        {
            try
            {
                if (!Engine.Absolute(p.ProgramDir)) return "Укажите полный путь к папке программы.";
                string dir=p.ProgramDir=Path.GetFullPath(p.ProgramDir).TrimEnd('\\','/');
                if (dir.Length<4 || Engine.SameDirectory(dir,Path.GetPathRoot(dir))) return "Выберите папку программы вне корня диска.";
                if (Directory.Exists(dir) && (File.GetAttributes(dir)&FileAttributes.ReparsePoint)!=0)
                    return "Выберите обычный каталог программы.";
                var old=InstallRecord.Detect(dir);
                if (Options.Action!="install" && old==null) return "Не найдена установка ML Course для выбранного действия.";
                if (old==null && Directory.Exists(dir) && Directory.EnumerateFileSystemEntries(dir).Any())
                    return "Выберите новую или пустую папку программы.";
                if (old!=null && old.AllUsers!=p.AllUsers) return "Нельзя менять область установки в той же папке.";
                if (p.AllUsers && (!p.OwnPython || p.ResetProgress || !string.IsNullOrEmpty(p.UserDir)
                    || !Engine.SameDirectory(dir,InstallPlan.DefaultProgramDir(true)) || Options.LocalLinks || Options.StartMenu!=null))
                    return "Для всех пользователей выберите встроенный Python, стандартный каталог Program Files и отдельные профили в документах.";
                string home=string.IsNullOrEmpty(p.UserDir)?InstallRecord.DefaultUserDir():p.UserDir;
                if (!Engine.Absolute(home) || Engine.Nested(home,dir) || Engine.Nested(dir,home))
                    return "Папка данных и папка программы должны быть отдельными. Укажите полные пути.";
                if (!p.OwnPython && (p.Existing==null || !p.Existing.Suitable || Engine.Nested(p.Existing.Exe,dir)))
                    return "Для отдельного окружения выберите доступный CPython 3.13 x64 вне каталога ML Course.";
                if (Options.Action=="repair" && (p.OwnPython!=(old.Mode=="own") ||
                    (!p.OwnPython && !Engine.SameDirectory(p.Existing.Exe,old.BasePython)) ||
                    p.ResetProgress || !Engine.SameDirectory(home,old.ResolveUserDir()) ||
                    old.DesktopMain!=p.DesktopMain || old.DesktopLearn!=p.DesktopLearn))
                    return "Восстановление сохраняет прежние параметры. Для их изменения выберите «Изменить параметры установки».";
                if (old!=null && !old.Legacy && old.RegisteredArp && !p.RegisterArp)
                    return "Для проверки используйте отдельную незарегистрированную установку.";
                if (p.RegisterArp && !string.IsNullOrEmpty(RegisteredDir(p.AllUsers)) &&
                    !Engine.SameDirectory(RegisteredDir(p.AllUsers),dir))
                    return "Другая копия ML Course уже зарегистрирована. Выберите её каталог для обновления.";
                return null;
            }
            catch(Exception e) { return e.Message; }
        }

        public InstallRecord Install(InstallPlan p,Action<int,string> progress,CancellationToken cancel)
        {
            var error=ValidateAction(p);
            if (error!=null) throw new InvalidOperationException(error);
            if (NeedsElevation(p)) throw new UnauthorizedAccessException("Нужны права администратора.");
            return Installed=Engine.Install(this,p,progress,cancel);
        }

        public int RunUninstallInteractive() { return Remove(true); }

        public int Remove(bool interactive)
        {
            var r=Report.Existing;
            if (r==null || r.Legacy) throw new InvalidOperationException("Не найдена установка ML Course с поддержкой удаления.");
            if (NeedsElevation(new InstallPlan{AllUsers=r.AllUsers}))
            {
                if (!interactive) return ExitCodes.NeedAdmin;
                System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(r.UninstallExe){UseShellExecute=true,Verb="runas"});
                return ExitCodes.Ok;
            }
            if (interactive && MessageBox.Show("Удалить ML Course "+r.Version+" из папки\n"+r.ProgramDir+"?\nДанные и проекты останутся.",
                Program.Title,MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.Yes) return ExitCodes.Cancelled;
            bool ok=Uninstaller.Remove(r,Log.Write);
            if (interactive) MessageBox.Show(ok?"Программа удалена. Учебные данные сохранены.":"Удаление не завершено. Закройте ML Course и повторите попытку.\n"+Log.Path,Program.Title);
            return ok?ExitCodes.Ok:ExitCodes.Error;
        }
    }
}
