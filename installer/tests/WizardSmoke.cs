using System;
using System.IO;
using System.Drawing;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

// Inspect the actual built wizard, without starting Setup or creating real links.
internal static class WizardSmoke
{
    static Form wizard;
    static BindingFlags flags=BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic;
    static object Field(string name) { return wizard.GetType().GetField(name,flags).GetValue(wizard); }
    static void Check(bool ok,string text) { if (!ok) throw new Exception(text); }

    static void Capture(string output,string name)
    {
        Application.DoEvents();
        var body=(Panel)Field("body");
        foreach (Control c in body.Controls)
        {
            if (c.Visible && c.Height<=0) throw new Exception(c.Text);
            Check(!c.Text.Contains("55 основных") && !c.Text.Contains("Опыты работают"),"Outdated course description");
        }
        using(var full=new Bitmap(wizard.Width,wizard.Height))
        {
            wizard.DrawToBitmap(full,new Rectangle(Point.Empty,full.Size));
            full.Save(Path.Combine(output,name+".png"));
        }
        Console.WriteLine(name+" "+wizard.DeviceDpi+" "+((Label)Field("header")).Text+" "+body.AutoScrollMinSize);
    }

    [STAThread] static void Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Console.OutputEncoding=System.Text.Encoding.UTF8;
        var setup=Assembly.LoadFile(Path.GetFullPath(args[0]));
        var options=setup.GetType("MLCourse.Setup.Options").GetMethod("Parse").Invoke(null,new object[]{new[]{"/local-links","/dir="+Path.GetFullPath(args[1])}});
        var session=Activator.CreateInstance(setup.GetType("MLCourse.Setup.Session"),new object[]{options});
        using (wizard=(Form)Activator.CreateInstance(setup.GetType("MLCourse.Setup.WizardForm"),new object[]{session}))
        {
            wizard.Opacity=0;wizard.ShowInTaskbar=false;
            wizard.Show(); Application.DoEvents();
            var next=(Button)Field("next");
            var end=DateTime.UtcNow.AddSeconds(90);
            for (int i=0;i<5;i++)
            {
                while(!next.Enabled && DateTime.UtcNow<end) { Application.DoEvents(); Thread.Sleep(40); }
                Check(next.Enabled && (int)Field("page")==i,"Page "+i);
                Capture(args[2],"step"+i);
                if (i<4) next.PerformClick();
            }
            Check(((RadioButton)Field("rbOwn")).Checked,"Default Python");
            Check(((RadioButton)Field("rbActionRepair")).Enabled,"Existing installation missing");
            Check(!((RadioButton)Field("resetProgress")).Checked,"Unexpected reset");
            Check(((TextBox)Field("tbDir")).Text==Path.GetFullPath(args[1]),"Directory mismatch");
            if (args.Length>3)
            {
                string profile=Path.GetFullPath(args[3]);
                ((TextBox)Field("tbUser")).Text=profile;
                ((CheckBox)Field("chkDesktopLearn")).Checked=true;
                next.PerformClick();
                var finish=DateTime.UtcNow.AddSeconds(150);
                while ((int)Field("page")==5 && DateTime.UtcNow<finish) { Application.DoEvents(); Thread.Sleep(40); }
                Capture(args[2],"installed");
                Check((int)Field("page")==6 && (int)Field("ExitCode")==0,"Wizard installation failed");
                ((CheckBox)Field("chkLaunch")).Checked=false;
                next.PerformClick();
                Console.WriteLine("OK: installation using wizard buttons");
                return;
            }
            ((Panel)Field("body")).Controls.Clear();
            wizard.GetType().GetMethod("BuildInstallView",flags).Invoke(wizard,null);
            Capture(args[2],"step5");
            var report=session.GetType().GetField("Report").GetValue(session);
            session.GetType().GetField("Installed").SetValue(session,report.GetType().GetField("Existing").GetValue(report));
            wizard.GetType().GetMethod("Show",flags,null,new[]{typeof(int)},null).Invoke(wizard,new object[]{6});
            Capture(args[2],"step6");
            wizard.Close();
        }
        var launcher=Assembly.LoadFile(Path.GetFullPath(Path.Combine(args[1],"launcher.exe")));
        var context=launcher.GetType("MLCourse.Setup.Program+LearningTrayContext");
        var tray=System.Runtime.Serialization.FormatterServices.GetUninitializedObject(context);
        using(var menu=(ContextMenuStrip)context.GetMethod("BuildMenu",flags).Invoke(tray,null))
        {
            menu.PerformLayout();
            menu.Size=menu.GetPreferredSize(Size.Empty);
            Check(menu.Items.Count==11,"Tray menu");
            using(var image=new Bitmap(menu.Width,menu.Height))
            {
                menu.DrawToBitmap(image,new Rectangle(Point.Empty,image.Size));
                image.Save(Path.Combine(args[2],"tray.png"));
            }
        }
        // Simulate an interrupted switch in a separate disposable directory.
        var tx=setup.GetType("MLCourse.Setup.InstallSwitch");
        string dir=Directory.CreateDirectory(Path.Combine(args[2],Guid.NewGuid().ToString("N"))).FullName;
        string pointer=Path.Combine(dir,"MLCourse-current.txt");
        string marker=Path.Combine(dir,"install.json");
        File.WriteAllText(pointer,"before");
        var transaction=Activator.CreateInstance(tx,new object[]{dir});
        foreach (var target in new[]{pointer,marker})
        {
            tx.GetMethod("TrackFile").Invoke(transaction,new object[]{target});
            File.WriteAllText(target,"staging");
        }
        tx.GetMethod("Recover").Invoke(null,new object[]{dir});
        Check(File.ReadAllText(pointer)=="before" && !File.Exists(marker),"Rollback");
        File.Delete(pointer); Directory.Delete(dir);
        Console.WriteLine("OK: wizard, tray menu and interrupted switch");
    }
}
