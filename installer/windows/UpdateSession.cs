using System;
using System.IO;
using System.IO.Pipes;
using System.Text;
using System.Diagnostics;
using System.Security.Principal;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32.SafeHandles;

namespace MLCourse.Setup
{
    internal sealed class UpdateBlocked : IOException
    {
        public readonly int Code;
        public UpdateBlocked(string why,int code=10) : base(why) { Code=code; }
    }

    internal static class UpdateSession
    {
        [DllImport("kernel32.dll",SetLastError=true)]
        static extern bool GetNamedPipeServerProcessId(SafePipeHandle pipe,out uint id);
        [DllImport("advapi32.dll",SetLastError=true)]
        static extern bool OpenProcessToken(IntPtr process,uint access,out IntPtr token);
        [DllImport("kernel32.dll")]
        static extern bool CloseHandle(IntPtr handle);

        static void Verify(Process process, InstallRecord old, NamedPipeClientStream pipe)
        {
            uint id;
            IntPtr token;
            if (!GetNamedPipeServerProcessId(pipe.SafePipeHandle,out id) || id!=process.Id ||
                process.SessionId!=Process.GetCurrentProcess().SessionId ||
                !String.Equals(process.MainModule.FileName,old.LauncherExe,StringComparison.OrdinalIgnoreCase) ||
                !OpenProcessToken(process.Handle,8,out token))
                throw new UpdateBlocked("Не удалось подтвердить, что служба принадлежит этой установке и сеансу.",11);
            try
            {
                using (var owner=new WindowsIdentity(token))
                    if (owner.User!=WindowsIdentity.GetCurrent().User)
                        throw new UpdateBlocked("Служба запущена другим пользователем.",11);
            }
            finally { CloseHandle(token); }
        }

        static string Read(StreamReader reader)
        {
            var task=reader.ReadLineAsync();
            if (!task.Wait(5000) || task.Result==null)
                throw new UpdateBlocked("Служба не ответила. Установка сохранена.");
            return task.Result;
        }

        public static void Stop(InstallRecord old,bool quiet,CancellationToken cancel,Action<string> log)
        {
            if (old==null || !LearnTrayControl.IsRunning(old.LauncherExe)) return;
            try { StopVerified(old,quiet,cancel,log); }
            catch (UpdateBlocked) { throw; }
            catch (Exception ex)
            {
                if (!(ex is IOException || ex is TimeoutException || ex is AggregateException ||
                      ex is InvalidOperationException || ex is System.ComponentModel.Win32Exception ||
                      ex is UnauthorizedAccessException)) throw;
                throw new UpdateBlocked("Не удалось подтвердить остановку ML Course. Повторите проверку. "+ex.Message,
                    ex is UnauthorizedAccessException || ex is System.ComponentModel.Win32Exception ? 11 : 10);
            }
        }

        static void StopVerified(InstallRecord old,bool quiet,CancellationToken cancel,Action<string> log)
        {
            if (old.Legacy || !File.Exists(Path.Combine(old.RuntimeDir,"launcher.exe")) ||
                !String.Equals(File.ReadAllText(Path.Combine(old.ProgramDir,"MLCourse-current.txt")).Trim(),
                    old.RuntimeDir,StringComparison.OrdinalIgnoreCase))
                throw new UpdateBlocked("Не удалось проверить активную версию ML Course.",11);
            foreach (var proc in Process.GetProcessesByName("launcher"))
            using (proc)
            {
                try { if (!String.Equals(proc.MainModule.FileName,old.LauncherExe,StringComparison.OrdinalIgnoreCase)) continue; }
                catch (Exception) { continue; }
                cancel.ThrowIfCancellationRequested();
                if (old.UpdateProtocol) Prepare(proc,old,quiet,cancel,log);
                else
                {
                    const string risk="Прежняя версия не может проверить сохранение ответов и завершение расчётов. "+
                        "Через 10 секунд прежняя служба может прервать незавершённый расчёт. Убедитесь, что всё сохранено и вычисления завершены.";
                    if (quiet) throw new UpdateBlocked(risk);
                    using (var pipe=new NamedPipeClientStream(".",LearnTrayControl.PipeName("course",old.ResolveUserDir()),PipeDirection.Out))
                    {
                        pipe.Connect(2000);
                        Verify(proc,old,pipe);
                        if (MessageBox.Show(risk+"\nОстановить и обновить ML Course?",Program.Title,
                                MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)
                            throw new OperationCanceledException();
                        Verify(proc,old,pipe);
                        using(var output=new StreamWriter(pipe,new UTF8Encoding(false)))output.WriteLine("shutdown");
                    }
                }
                if (!proc.WaitForExit(15000)) throw new UpdateBlocked("Служба ещё работает. Переключение отменено.",9);
                log("ML Course завершил работу перед обновлением.");
            }
            if (!LearnTrayControl.WaitForExit(old.LauncherExe,2000))
                throw new UpdateBlocked("Обнаружена другая активная копия ML Course.",11);
        }

        static void Prepare(Process proc,InstallRecord old,bool quiet,CancellationToken cancel,Action<string> log)
        {
            while (true)
            {
                string op=Guid.NewGuid().ToString("N"), state="";
                using (var pipe=new NamedPipeClientStream(".",LearnTrayControl.UpdatePipe(old.InstallId,proc.Id),
                        PipeDirection.InOut,PipeOptions.Asynchronous))
                {
                    pipe.Connect(3500);
                    Verify(proc,old,pipe);
                    using (var reader=new StreamReader(pipe,Encoding.UTF8,true,1024,true))
                    using (var writer=new StreamWriter(pipe,new UTF8Encoding(false),1024,true))
                    {
                        writer.AutoFlush=true;
                        string[] hello=Read(reader).Split('\t');
                        if (hello.Length!=4 || hello[0]!="ML1" || hello[1]!=old.InstallId ||
                            hello[2]!=old.RuntimeId || !Path.IsPathRooted(hello[3]))
                            throw new UpdateBlocked("Служба запущена из другой установки.",11);
                        bool committed=false;
                        try
                        {
                            var timer=Stopwatch.StartNew();
                            do
                            {
                                cancel.ThrowIfCancellationRequested();
                                writer.WriteLine("prepare "+op);
                                state=Read(reader);
                                if (state=="ready")
                                {
                                    Verify(proc,old,pipe);
                                    cancel.ThrowIfCancellationRequested();
                                    writer.WriteLine("commit "+op);
                                    state=Read(reader);
                                    if (state=="ready") { committed=true;log("Сохранение завершено. Закрываем ML Course.");return; }
                                    break;
                                }
                                if (state=="conflict" || state=="write")break;
                                if (timer.ElapsedMilliseconds<400) log("Ожидание записи результатов и ответа вкладок.");
                                Thread.Sleep(400);
                            } while(timer.ElapsedMilliseconds<(state=="busy"?65000:8000));
                        }
                        finally
                        {
                            if (!committed)try { writer.WriteLine("cancel "+op);Read(reader); } catch(Exception) { }
                        }
                    }
                }
                string why=state=="busy"?"Выполняется программа. Дождитесь завершения задания.":
                    state=="conflict"?"Изменения не подтверждены. Проверьте черновики, файл программы и открытые формы.":
                    state=="write"?"Не удалось записать результат. Проверьте файлы проекта.":
                    "Не все вкладки подтвердили сохранение. Вернитесь к занятию и проверьте ответы.";
                if (quiet || MessageBox.Show(why+"\nПовторить проверку?",Program.Title,MessageBoxButtons.RetryCancel,
                    MessageBoxIcon.Warning)!=DialogResult.Retry) throw new UpdateBlocked(why,state=="busy"?9:10);
            }
        }
    }
}
