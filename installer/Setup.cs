// Per-user bootstrapper. Keep every working version and switch shortcuts only
// after installing the locked dependencies and running the offline check.
using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Drawing;

internal static class Setup {
    static bool silent, shortcuts=true;
    static string target, folder, kind, log;
    static Label status;
    static void Say(string s) {
        File.AppendAllText(log, s + Environment.NewLine, Encoding.UTF8);
        if(status!=null) status.Invoke(new Action(delegate {status.Text=s;}));
    }
    static string Q(string name) { return "\""+name+"\""; }
    static string Python(string name) { return Path.Combine(folder,"python",name+".exe"); }
    static void Run(string args) {
        var i=new ProcessStartInfo(Python("python"),"-I -X utf8 "+args);
        i.UseShellExecute=false;
        i.CreateNoWindow=true;
        i.RedirectStandardOutput=i.RedirectStandardError=true;
        i.StandardOutputEncoding=i.StandardErrorEncoding=Encoding.UTF8;
        i.WorkingDirectory=folder;
        i.EnvironmentVariables["PIP_CONFIG_FILE"]="NUL";
        using(var p=new Process()){
            p.StartInfo=i;
            var text=new StringBuilder();
            DataReceivedEventHandler write=delegate(object sender,DataReceivedEventArgs e){
                if(e.Data!=null)lock(text)text.AppendLine(e.Data);
            };
            p.OutputDataReceived+=write;
            p.ErrorDataReceived+=write;
            p.Start();
            p.BeginOutputReadLine();p.BeginErrorReadLine();
            p.WaitForExit();
            File.AppendAllText(log,text.ToString(),Encoding.UTF8);
            if(p.ExitCode!=0) throw new Exception("Сбой Python. Откройте журнал установки.");
        }
    }
    static void Link(string dir,string title,string exe,string args){
        Type type=Type.GetTypeFromProgID("WScript.Shell");
        object sh=Activator.CreateInstance(type);
        object item=type.InvokeMember("CreateShortcut",BindingFlags.InvokeMethod,null,sh,
            new object[]{Path.Combine(dir,"MLLab — "+title+".lnk")});
        Type k=item.GetType();
        k.InvokeMember("TargetPath",BindingFlags.SetProperty,null,item,new object[]{exe});
        k.InvokeMember("Arguments",BindingFlags.SetProperty,null,item,new object[]{args});
        k.InvokeMember("WorkingDirectory",BindingFlags.SetProperty,null,item,new object[]{folder});
        k.InvokeMember("Save",BindingFlags.InvokeMethod,null,item,null);
    }
    static void Install() {
        Directory.CreateDirectory(target);
        folder=Path.Combine(target,"app-"+DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,5));
        Directory.CreateDirectory(folder);
        log=Path.Combine(folder,"install.log");
        Say("1 / 4    Распаковка Python и курса");
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Payload"))
        using(var zip=new ZipArchive(stream, ZipArchiveMode.Read)){
            foreach(var entry in zip.Entries) {
                string dest=Path.GetFullPath(Path.Combine(folder,entry.FullName));
                if(!dest.StartsWith(folder+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("Проверьте комплект установки");
                Directory.CreateDirectory(Path.GetDirectoryName(dest));
                entry.ExtractToFile(dest);
            }
        }
        bool lite=kind=="Lite";
        Say(lite?"2 / 4    Загрузка пакетов с PyPI и проверка SHA-256":"2 / 4    Установка пакетов без сети");
        string pip="-m pip --isolated --disable-pip-version-check --no-cache-dir install --no-compile --no-input --only-binary=:all: ";
        Run(pip+(lite?"--index-url https://pypi.org/simple ":"--no-index --find-links wheels ")+"--require-hashes -r requirements.lock");
        string wheel=Directory.GetFiles(folder,"mai_course-*.whl")[0];
        Run(pip+"--no-deps --no-index "+Q(wheel));
        Say("3 / 4    Проверка среды, данных и запуска");
        Run("-m pip --isolated --disable-pip-version-check check");
        Run("-m mllab doctor");
        Run("-c "+Q("from mllab.courseware import model; print(model('01.01').evaluate({})['title']); import matplotlib"));
        Say("4 / 4    Настройка меню");
        string links=shortcuts?Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"MLLab"):Path.Combine(folder,"Меню");
        Directory.CreateDirectory(links);
        Link(links,"интерактивный курс",Python("pythonw"),"-I -X utf8 -m mllab");
        Link(links,"демонстрации преподавателя",Python("pythonw"),"-I -X utf8 -m mllab demo");
        Link(links,"консоль Python",Python("python"),"-I -X utf8");
        Link(links,"документация",Python("pythonw"),"-I -X utf8 -m mllab help");
        File.WriteAllText(Path.Combine(target,"MLLab-current.txt"),folder,Encoding.UTF8);
        Say("Готово. Ярлыки находятся в папке "+links);
    }
    static int RunSetup() {
        try {
            Install();
            if(!silent && MessageBox.Show("Установка завершена. Открыть интерактивный курс?","MLLab",
                MessageBoxButtons.YesNo, MessageBoxIcon.Information)==DialogResult.Yes)
                Process.Start(Python("pythonw"),"-I -X utf8 -m mllab");
            return 0;
        }catch(Exception e){
            if(log!=null)try{File.AppendAllText(log,e.ToString());}catch{}
            if(!silent)MessageBox.Show(e.Message+Environment.NewLine+log,"MLLab",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
    [STAThread] static int Main(string[] args){
        Application.EnableVisualStyles();
        kind=Assembly.GetExecutingAssembly().GetManifestResourceStream("Lite")!=null?"Lite":"Offline";
        target=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","MLLab");
        foreach(string arg in args){
            if(arg=="/quiet") silent=true;
            if(arg=="/local-links") shortcuts=false;
            if(arg.StartsWith("/target:",StringComparison.OrdinalIgnoreCase))target=Path.GetFullPath(arg.Substring(8));
        }
        if(silent)return RunSetup();
        var form=new Form{Text="MLLab   /   "+kind,StartPosition=FormStartPosition.CenterScreen,ClientSize=new Size(598,244),
            FormBorderStyle=FormBorderStyle.FixedDialog, MaximizeBox=false, Font=new Font("Segoe UI",10)};
        var caption=new Label{Left=22,Top=19,Width=556,Height=38,Text="Машинное обучение",Font=new Font("Segoe UI",17,FontStyle.Bold)};
        var path=new TextBox{Left=25,Top=76,Width=494,Text=target};
        var pick=new Button{Left=525,Top=74,Width=42,Height=30,Text="…"};
        pick.Click+=delegate {using(var chooser=new FolderBrowserDialog()){
            chooser.Description="Выберите каталог MLLab";
            if(chooser.ShowDialog()==DialogResult.OK)path.Text=chooser.SelectedPath;
        }};
        status=new Label{Left=24,Top=116,Width=555,Height=48,Text=(kind=="Lite"?"Понадобится интернет для загрузки зависимостей.":"Всё необходимое включено в установщик.")+"\nУчебные проекты хранятся отдельно в документах пользователя."};
        var start=new Button{Text="Установить",Left=418,Top=177,Width=148,Height=42};
        var bar=new ProgressBar{Left=25,Top=191,Height=10,Width=365,Style=ProgressBarStyle.Marquee,Visible=false};
        int result=2;bool working=false;
        form.FormClosing+=delegate(object o,FormClosingEventArgs e){if(working)e.Cancel=true;};
        start.Click+=delegate{
            try{target=Path.GetFullPath(path.Text);}catch{MessageBox.Show("Выберите корректный путь.");return;}
            start.Enabled=pick.Enabled=path.Enabled=false;bar.Visible=working=true;
            var t=new Thread(new ThreadStart(delegate{
                result=RunSetup();
                form.Invoke(new Action(delegate{working=false;form.Close();}));
            }));
            t.SetApartmentState(ApartmentState.STA);t.Start();
        };
        form.Controls.AddRange(new Control[]{caption,path,pick,status,start,bar});
        Application.Run(form);
        return result;
    }
}
