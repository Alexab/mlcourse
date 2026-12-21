using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace MLCourse.Setup
{
    /// <summary>Stable entry point shared by the console, Learn, docs and uninstall shortcuts.</summary>
    internal static class Program
    {
        const string Title = "ML Course";
        static bool quiet;
        static string sourceRoot;

        [STAThread]
        static int Main(string[] args)
        {
            int? configuredExit = DpiBootstrap.Run(args);
            if (configuredExit.HasValue) return configuredExit.Value;
            AppContext.SetSwitch("Switch.System.IO.BlockLongPaths", false);
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            string exe = Process.GetCurrentProcess().MainModule.FileName;
            string programDir = Path.GetDirectoryName(exe);
            bool removing = Path.GetFileNameWithoutExtension(exe).Equals("uninstall",StringComparison.OrdinalIgnoreCase);
            string command = removing ? "uninstall" : args.Length==0 ? "learn" : args[0].ToLowerInvariant();
            quiet = command=="background" || command=="stop" || command=="exit" || Array.Exists(args,x=>x=="/quiet");
            try
            {
                if (command == "uninstall") return Uninstall(exe, programDir, args);
                InstallRecord record;
                string home, route = "";
                if (command == "source" && args.Length==5)
                {
                    // A plain Windows wheel or checkout uses its own interpreter.
                    sourceRoot = Path.GetFullPath(args[2]);
                    record = new InstallRecord { Python=Path.GetFullPath(args[1]), ProgramDir=programDir };
                    home = Path.GetFullPath(args[3]); route=args[4];
                    command="learn";
                }
                else
                {
                    record=InstallRecord.Load(programDir);
                    if (record==null) return Fail("Не найден файл установки ML Course. Запустите восстановление.");
                    home = args.Length>1 && args[1]!="/quiet" ? Path.GetFullPath(args[1]) : record.ResolveUserDir();
                    if (command=="console" || command=="doctor")
                    {
                        Directory.CreateDirectory(home);
                        var start = new ProcessStartInfo(record.Python,command=="doctor"
                            ? "-I -X utf8 -i -m mlcourse doctor" : "-I -X utf8")
                            { UseShellExecute=false, WorkingDirectory=home, CreateNoWindow=false };
                        Proc.CleanPythonEnv(start.Environment,record.Python);
                        Process.Start(start);
                        return 0;
                    }
                    if (command=="stop" || command=="exit")
                        return LearnTrayControl.Send("course",home,command=="stop"?"stop":"shutdown",2500) ? 0 : 1;
                    if (command=="demo") route="demo";
                    else if (command=="docs") route="help";
                    else if (command=="report") route="history";
                    else if (command=="learn") route=args.Length>2?args[2]:"";
                    else if (command!="background") return Fail("Неизвестная команда ML Course.");
                }
                if (sourceRoot==null)
                {
                    using (var guard=new Mutex(false,@"Local\MLCourse-Switch-"+record.InstallId))
                    {
                        try { if (!guard.WaitOne(0)) return Fail("Дождитесь окончания обновления ML Course."); }
                        catch(AbandonedMutexException) { }
                        guard.ReleaseMutex();
                    }
                }
                if (!ValidRoute(route)) return Fail("Неверная ссылка на занятие.");
                Directory.CreateDirectory(home);
                return RunLearningTray(record,home,route,command=="background");
            }
            catch (Exception e) { return Fail(e.Message); }
        }

        static bool ValidRoute(string route)
        {
            return System.Text.RegularExpressions.Regex.IsMatch(route,@"\A[a-zA-Z0-9._/-]{0,100}\z");
        }

        static int RunLearningTray(InstallRecord record, string workspace, string route, bool background)
        {
            string pipeName = LearnTrayControl.PipeName("course", workspace);
            bool created;
            using (var mutex = new Mutex(true, pipeName, out created))
            {
                if (!created)
                {
                    if (background || LearnTrayControl.Send("course", workspace, "open:" + route, 65000)) return 0;
                    return Fail("Служба ML Course уже запущена, но не ответила.");
                }

                string logs = Path.Combine(workspace,"logs");
                Directory.CreateDirectory(logs);
                string logPath = Path.Combine(logs, "learn-launcher.log");
                var run = new List<string>{sourceRoot==null?"-I":"-E","-X","utf8"};
                if (sourceRoot==null) run.AddRange(new[]{"-m","mlcourse"});
                else run.AddRange(new[]{"-c","import sys,runpy;sys.path.insert(0,sys.argv.pop(1));runpy.run_module('mlcourse',run_name='__main__')",sourceRoot});
                run.AddRange(new[]{"ui","--home",workspace,"--no-browser","--launcher-ready"});
                var start = new ProcessStartInfo(record.Python,Proc.Join(run))
                {
                    UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=workspace,
                    RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,
                    StandardErrorEncoding=Encoding.UTF8
                };
                Proc.CleanPythonEnv(start.Environment,record.Python);
                Process process = Process.Start(start);
                if (process == null) return Fail("Не удалось запустить учебный помощник.");
                var startupError = new StringBuilder();
                var logLock = new object();
                Action<string> writeLog = line =>
                {
                    if (line == null) return;
                    try { lock (logLock) File.AppendAllText(logPath, DateTime.Now.ToString("s") + " " + line + Environment.NewLine, Encoding.UTF8); }
                    catch (IOException) { } catch (UnauthorizedAccessException) { }
                };
                process.ErrorDataReceived += (s, e) => { if (e.Data != null) { lock (startupError) startupError.AppendLine(e.Data); writeLog(e.Data); } };
                process.BeginErrorReadLine();
                string readyLine = null;
                try
                {
                    var read = process.StandardOutput.ReadLineAsync();
                    if (!read.Wait(TimeSpan.FromSeconds(60))) throw new TimeoutException("Сервер не сообщил адрес за 60 секунд.");
                    readyLine = read.Result;
                    if (readyLine == null || !readyLine.StartsWith("MLCOURSE_READY\t", StringComparison.Ordinal))
                    {
                        string error; lock (startupError) error = startupError.ToString();
                        throw new InvalidOperationException(string.IsNullOrWhiteSpace(error) ? "Помощник завершился до запуска страницы." : error.Trim());
                    }
                    string json = readyLine.Substring("MLCOURSE_READY\t".Length);
                    var data = Json.Parse(json);
                    string url = Json.Str(data, "url"), token = Json.Str(data, "token");
                    if (!IsLoopbackUrl(url) || string.IsNullOrWhiteSpace(token))
                        throw new InvalidOperationException("Помощник вернул некорректный адрес или токен.");
                    writeLog("Служба ML Course запущена. " + url);
                    var context = new LearningTrayContext(workspace, pipeName, url, token, process, mutex, logPath);
                    if (sourceRoot==null) context.ListenForSetup(record,Json.Str(data,"update"));
                    if (!background) context.OpenBrowser(route);
                    Application.Run(context);
                    return 0;
                }
                catch (Exception e)
                {
                    try { Proc.KillTree(process); } catch (Exception) { }
                    writeLog("Ошибка запуска: " + e);
                    return Fail("Не удалось открыть учебный помощник: " + e.Message + "\nЖурнал: " + logPath);
                }
            }
        }

        static bool IsLoopbackUrl(string value)
        {
            Uri uri;
            return Uri.TryCreate(value, UriKind.Absolute, out uri) && uri.Scheme == "http" &&
                (uri.Host == "127.0.0.1" || uri.Host == "localhost") && uri.IsLoopback;
        }

        sealed class LearningTrayContext : ApplicationContext
        {
            readonly string workspace, pipeName, url, token, logPath;
            readonly Process server; readonly Mutex mutex; readonly NotifyIcon icon; readonly Form dispatcher;

            public LearningTrayContext(string folder, string pipe, string page, string apiToken,
                Process child, Mutex owner, string log)
            {
                workspace = folder; pipeName = pipe; url = page; token = apiToken;
                server = child; mutex = owner; logPath = log;
                dispatcher = new Form { ShowInTaskbar = false, ShowIcon = false, Opacity = 0,
                    FormBorderStyle = FormBorderStyle.FixedToolWindow, WindowState = FormWindowState.Minimized };
                dispatcher.Show(); dispatcher.Hide();
                var menu = BuildMenu();
                using (var stream = typeof(Program).Assembly.GetManifestResourceStream("app.ico"))
                    icon = new NotifyIcon { Icon = new Icon(stream, SystemInformation.SmallIconSize),
                        Text="ML Course — машинное обучение",ContextMenuStrip=menu,Visible=true };
                icon.DoubleClick += (s,e)=>OpenBrowser("");
                server.Exited += (s,e)=> {
                    try { dispatcher.BeginInvoke((Action)ExitThread); } catch (InvalidOperationException) { }
                };
                server.EnableRaisingEvents = true;
                new Thread(PipeLoop) { IsBackground = true, Name = "ML Course tray pipe" }.Start();
            }

            ContextMenuStrip BuildMenu()
            {
                var menu = new ContextMenuStrip();
                menu.Items.Add("Открыть курс", null, (s,e)=>OpenBrowser(""));
                menu.Items.Add("Демонстрации преподавателя", null, (s,e)=>OpenBrowser("demo"));
                menu.Items.Add("Отчёт и прогресс", null, (s,e)=>OpenBrowser("history"));
                menu.Items.Add("Справочник", null, (s,e)=>OpenBrowser("help"));
                menu.Items.Add(new ToolStripSeparator());
                menu.Items.Add("Открыть папку ML Course", null, (s,e)=>OpenFolder());
                menu.Items.Add("Остановить задание", null, (s,e)=>StopJob());
                menu.Items.Add("Открыть журнал", null, (s,e)=>OpenLog());
                menu.Items.Add("Сбросить прогресс курса…", null, (s,e)=>ResetProgress());
                menu.Items.Add(new ToolStripSeparator());
                menu.Items.Add("Завершить", null, (s,e)=>Shutdown());
                return menu;
            }

            public void OpenBrowser(string route)
            {
                try { Process.Start(new ProcessStartInfo(url + "#" + route) { UseShellExecute = true }); }
                catch (Exception e) { MessageBox.Show("Не удалось открыть браузер: " + e.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error); }
            }
            void OpenFolder() { try { Process.Start(new ProcessStartInfo("explorer.exe", Proc.Quote(workspace)) { UseShellExecute = false }); } catch (Exception e) { MessageBox.Show(e.Message, Title); } }
            void OpenLog() { try { Process.Start(new ProcessStartInfo(logPath) { UseShellExecute = true }); } catch (Exception e) { MessageBox.Show(e.Message, Title); } }

            // The updater never sends the ordinary tray shutdown (which can kill a hung child).
            public void ListenForSetup(InstallRecord record,string updateToken)
            {
                string name=LearnTrayControl.UpdatePipe(record.InstallId,Process.GetCurrentProcess().Id);
                new Thread(()=>{
                    while (!server.HasExited)
                    {
                        try
                        {
                            var security=new PipeSecurity();
                            security.SetAccessRuleProtection(true,false);
                            security.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User,
                                PipeAccessRights.FullControl,AccessControlType.Allow));
                            using (var pipe=new NamedPipeServerStream(name,PipeDirection.InOut,1,
                                   PipeTransmissionMode.Byte,PipeOptions.Asynchronous,0,0,security))
                            {
                                pipe.WaitForConnection();
                                using (var input=new StreamReader(pipe,Encoding.UTF8,true,1024,true))
                                using (var output=new StreamWriter(pipe,new UTF8Encoding(false),1024,true))
                                {
                                    output.AutoFlush=true;
                                    output.WriteLine("ML1\t"+record.InstallId+"\t"+record.RuntimeId+"\t"+workspace);
                                    while (true)
                                    {
                                        var read=input.ReadLineAsync();
                                        if (!read.Wait(12000) || read.Result==null) break;
                                        string[] cmd=read.Result.Split(' ');
                                        Guid op;
                                        if (cmd.Length!=2 || !Guid.TryParseExact(cmd[1],"N",out op) ||
                                            !Array.Exists(new[]{"prepare","commit","cancel"},x=>x==cmd[0])) break;
                                        var req=(System.Net.HttpWebRequest)System.Net.WebRequest.Create(url.TrimEnd('/')+"/api/update");
                                        req.Method="POST"; req.ContentType="application/json"; req.Timeout=3500;
                                        req.Proxy=null; req.AllowAutoRedirect=false;
                                        req.Headers["X-MLCourse"]=token; req.Headers["X-Update"]=updateToken;
                                        byte[] data=Encoding.UTF8.GetBytes("{\"request\":\""+cmd[1]+"\",\"action\":\""+cmd[0]+"\"}");
                                        req.ContentLength=data.Length;
                                        using (var stream=req.GetRequestStream()) stream.Write(data,0,data.Length);
                                        using (var rsp=req.GetResponse())
                                        using (var sr=new StreamReader(rsp.GetResponseStream()))
                                            output.WriteLine(Json.Str(Json.Parse(sr.ReadToEnd()),"state"));
                                        if (cmd[0]!="prepare") break;
                                    }
                                }
                            }
                        }
                        catch (Exception) { Thread.Sleep(150); }
                    }
                }){ IsBackground=true,Name="ML Course setup pipe" }.Start();
            }

            void PipeLoop()
            {
                while (!server.HasExited)
                {
                    try
                    {
                        var security = new PipeSecurity();
                        security.SetAccessRuleProtection(true, false);
                        security.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User,
                            PipeAccessRights.FullControl, AccessControlType.Allow));
                        security.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null),
                            PipeAccessRights.FullControl, AccessControlType.Allow));
                        using (var pipe = new NamedPipeServerStream(pipeName, PipeDirection.In, 1,
                            PipeTransmissionMode.Byte, PipeOptions.Asynchronous, 0, 0, security))
                        {
                            pipe.WaitForConnection();
                            using (var reader = new StreamReader(pipe, Encoding.UTF8))
                            {
                                string command = reader.ReadLine();
                                if (command!=null && command.StartsWith("open:") && ValidRoute(command.Substring(5)))
                                    dispatcher.BeginInvoke((Action)(()=>OpenBrowser(command.Substring(5))));
                                else if (command == "stop") dispatcher.BeginInvoke((Action)(()=>Post("/api/stop-active")));
                                else if (command == "shutdown") dispatcher.BeginInvoke((Action)Shutdown);
                            }
                        }
                    }
                    catch (Exception) { return; }
                }
            }

            void StopJob()
            {
                if (!Post("/api/stop-active"))
                    MessageBox.Show("Нет запущенного задания или служба недоступна.",Title);
            }

            void ResetProgress()
            {
                using (var prompt=new Form{ Text="Сброс прогресса ML Course",StartPosition=FormStartPosition.CenterScreen,
                    Font=SystemFonts.MessageBoxFont,AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,
                    MinimizeBox=false,MaximizeBox=false,FormBorderStyle=FormBorderStyle.FixedDialog })
                {
                    var panel=new FlowLayoutPanel {AutoSize=true,FlowDirection=FlowDirection.TopDown,Padding=new Padding(14),WrapContents=false};
                    var line=new TextBox {Width=380};
                    var yes=new Button {Text="Сбросить",Enabled=false,DialogResult=DialogResult.OK,AutoSize=true};
                    var no=new Button {Text="Отмена",DialogResult=DialogResult.Cancel,AutoSize=true};
                    panel.Controls.Add(new Label {AutoSize=true,MaximumSize=new Size(400,0),UseMnemonic=false,
                        Text="Зачёты, ответы и сохранённые эксперименты будут сброшены.\n"+workspace+
                        "\n\nБаза сохранится в backups. Проекты и результаты останутся. Сохраните изменения в редакторе.\n\nВведите СБРОС для подтверждения."});
                    panel.Controls.Add(line);
                    var buttons=new FlowLayoutPanel{AutoSize=true};
                    buttons.Controls.Add(no); buttons.Controls.Add(yes); panel.Controls.Add(buttons);
                    line.TextChanged+=(s,e)=>yes.Enabled=line.Text=="СБРОС";
                    prompt.Controls.Add(panel); prompt.CancelButton=no;
                    if (prompt.ShowDialog()!=DialogResult.OK || line.Text!="СБРОС") return;
                }
                if (Post("/api/reset", "{\"confirm\":\"СБРОС\"}"))
                    MessageBox.Show("Резервная копия сохранена в backups. Обновите открытые страницы курса.",Title);
                else MessageBox.Show("Не удалось подтвердить сброс. Дождитесь окончания задания и проверьте журнал.",Title);
            }

            bool Post(string path, string json = "{}")
            {
                try
                {
                    var request = (System.Net.HttpWebRequest)System.Net.WebRequest.Create(url.TrimEnd('/') + path);
                    request.Method = "POST"; request.ContentType = "application/json"; request.Timeout = 10000; request.Proxy=null; request.AllowAutoRedirect=false;
                    request.Headers["X-MLCourse"] = token;
                    request.Headers["Origin"] = new Uri(url).GetLeftPart(UriPartial.Authority);
                    byte[] body = Encoding.UTF8.GetBytes(json); request.ContentLength = body.Length;
                    using (var stream = request.GetRequestStream()) stream.Write(body, 0, body.Length);
                    using (var response = (System.Net.HttpWebResponse)request.GetResponse()) { return (int)response.StatusCode < 300; }
                }
                catch (Exception e)
                {
                    try { File.AppendAllText(logPath,DateTime.Now.ToString("s")+" "+e.Message+Environment.NewLine,Encoding.UTF8); }
                    catch(IOException) { } catch(UnauthorizedAccessException) { }
                    return false;
                }
            }

            void Shutdown()
            {
                Post("/api/shutdown");
                if (!server.WaitForExit(10000)) Proc.KillTree(server);
                ExitThread();
            }

            protected override void ExitThreadCore()
            {
                if (dispatcher.IsDisposed) return;
                icon.Visible = false;
                icon.ContextMenuStrip.Dispose();
                icon.Icon.Dispose();
                icon.Dispose();
                dispatcher.Dispose();
                if (server != null && !server.HasExited) Proc.KillTree(server);
                if (mutex != null) { try { mutex.ReleaseMutex(); } catch (ApplicationException) { } }
                base.ExitThreadCore();
            }
        }

        static int Uninstall(string exe, string programDir, string[] args)
        {
            quiet = Array.Exists(args, a => a.Equals("/quiet", StringComparison.OrdinalIgnoreCase));
            int fromIndex = Array.FindIndex(args, a => a.Equals("/from", StringComparison.OrdinalIgnoreCase));
            string target = fromIndex >= 0 && fromIndex + 1 < args.Length ? args[fromIndex + 1] : programDir;
            InstallRecord record = InstallRecord.Load(target);
            if (record == null) return Fail("Не найдено install.json в " + target);
            string rest = "uninstall /from " + Proc.Quote(target) + (quiet ? " /quiet" : "");
            if (record.AllUsers && !IsAdmin())
            {
                string copy = CopyToTemp(exe);
                try { Process.Start(new ProcessStartInfo(copy, rest) { UseShellExecute = true, Verb = "runas",WorkingDirectory=Path.GetTempPath() }); return 0; }
                catch (System.ComponentModel.Win32Exception) { return Fail("Для удаления нужны права администратора."); }
            }
            if (exe.StartsWith(target.TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase))
            {
                // The worker must be able to remove the original executable.
                // For synchronous deployment use Setup /quiet /action=uninstall.
                string copy=CopyToTemp(exe);
                Process.Start(new ProcessStartInfo(copy,rest){UseShellExecute=false,WorkingDirectory=Path.GetTempPath()});
                return 0;
            }
            if (!quiet && MessageBox.Show("Удалить ML Course " + record.Version + "?\n\nУчебные данные в «" +
                record.ResolveUserDir() + "» останутся.", Title, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return 5;
            var log = new List<string>();
            bool ok=false;
            using(var guard=new Mutex(false,@"Local\MLCourse-Setup"))
            {
                bool acquired;
                try { acquired=guard.WaitOne(0); } catch(AbandonedMutexException) { acquired=true; }
                if (!acquired) return Fail("Дождитесь завершения установки ML Course.");
                ok=Uninstaller.Remove(record, log.Add);
            }
            if (!quiet) MessageBox.Show(ok ? "ML Course удалён. Рабочие данные сохранены." : "Удаление не завершено. Закройте ML Course через значок в области уведомлений и повторите попытку.\n"+target+"\n"+string.Join("\n",log),
                Title, MessageBoxButtons.OK, ok ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
            return ok ? 0 : 1;
        }

        static string CopyToTemp(string exe)
        {
            string tmp = Path.Combine(Path.GetTempPath(), "mlcourse-uninstall-" + Guid.NewGuid().ToString("N").Substring(0, 8) + ".exe");
            File.Copy(exe, tmp, true); return tmp;
        }
        static bool IsAdmin() { return new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator); }
        static int Fail(string message) { if (!quiet) MessageBox.Show(message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error); return 1; }
    }
}
