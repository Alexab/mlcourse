using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace MLCourse.Setup
{
    /// <summary>
    /// Мастер установки: о программе → проверка компьютера → выбор Python → папки и ярлыки → установка → готово.
    /// В режиме /passive (повторный запуск с правами администратора) сразу идёт установка.
    ///
    /// WinForms scales existing controls once; dynamically created pages use the current DeviceDpi.
    /// </summary>
    internal sealed class WizardForm : Form
    {
        const int PageWelcomeIndex = 0;
        const int PageAnalysisIndex = 1;
        const int PageActionIndex = 2;
        const int PageModeIndex = 3;
        const int PageFoldersIndex = 4;
        const int PageInstallIndex = 5;
        const int PageDoneIndex = 6;

        readonly Session s;
        bool initialized;
        float scale { get { return initialized ? DeviceDpi / 96f : 1f; } }
        readonly Label header, subHeader;
        readonly Panel body;
        readonly Button back, next, cancel;
        int page;
        public int ExitCode = ExitCodes.Cancelled;
        CancellationTokenSource cts;
        bool busy;

        RadioButton rbOwn, rbExisting;
        RadioButton rbActionInstall, rbActionRepair, rbActionModify, rbActionUninstall;
        ComboBox cbPython;
        TextBox tbDir, tbUser;
        CheckBox chkAllUsers, chkDesktopMain, chkDesktopLearn, chkLaunch;
        RadioButton resetProgress;
        ProgressBar bar;
        Label stage;
        TextBox logBox;
        InstallPlan plan;

        static readonly Font BaseFont = new Font("Segoe UI", 9f);

        int D(int px) { return (int)Math.Round(px * scale); }

        int BodyWidth { get { return body.ClientSize.Width - body.Padding.Horizontal; } }
        int BodyHeight { get { return body.ClientSize.Height - body.Padding.Vertical; } }

        public WizardForm(Session session)
        {
            s = session;
            SuspendLayout();
            AutoScaleDimensions = new SizeF(96f, 96f);
            AutoScaleMode = AutoScaleMode.Dpi;
            Text = Program.Title + " " + BuildVersion.Text + (s.IsLite ? " (Lite)" : " (Offline)");
            Font = BaseFont;
            ClientSize = new Size(D(680), D(500));
            FormBorderStyle = FormBorderStyle.Sizable;
            MaximizeBox = true;
            MinimumSize = new Size(480, 360);
            StartPosition = FormStartPosition.CenterScreen;
            using (var ico = Assembly.GetExecutingAssembly().GetManifestResourceStream("app.ico"))
                if (ico != null) Icon = new Icon(ico);

            var headerFont = new Font("Segoe UI", 13f, FontStyle.Bold);
            header = new Label { Dock = DockStyle.Fill, AutoSize = true, Font = headerFont, Margin = new Padding(0, 0, 0, 4) };
            subHeader = new Label { Dock = DockStyle.Fill, AutoSize = true, ForeColor = Color.DimGray, Margin = Padding.Empty };
            var top = new TableLayoutPanel { Dock = DockStyle.Top, AutoSize = true, ColumnCount = 1,
                Padding = new Padding(16, 10, 16, 10), BackColor = Color.White };
            top.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            top.Controls.Add(header, 0, 0);
            top.Controls.Add(subHeader, 0, 1);
            var line = new Label { Dock = DockStyle.Top, Height = 1, BackColor = Color.Silver };

            var bottom = new FlowLayoutPanel { Dock = DockStyle.Bottom, AutoSize = true,
                AutoSizeMode = AutoSizeMode.GrowAndShrink, FlowDirection = FlowDirection.RightToLeft,
                WrapContents = true, Padding = new Padding(8) };
            back = new Button { Text = "< Назад", TabIndex = 0, AutoSize = true, MinimumSize = new Size(100, 30) };
            next = new Button { Text = "Далее >", TabIndex = 1, AutoSize = true, MinimumSize = new Size(116, 30) };
            cancel = new Button { Text = "Отмена", TabIndex = 2, AutoSize = true, MinimumSize = new Size(100, 30) };
            bottom.Controls.AddRange(new Control[] { cancel, next, back });
            back.Click += (o, e) => {
                if (page==PageFoldersIndex)
                {
                    s.Options.Dir=tbDir.Text; s.Options.UserDir=chkAllUsers.Checked?null:tbUser.Text;
                    s.Options.AllUsers=chkAllUsers.Checked; s.Options.AllUsersSpecified=true;
                    s.Options.DesktopMain=chkDesktopMain.Checked; s.Options.DesktopMainSpecified=true;
                    s.Options.DesktopLearn=chkDesktopLearn.Checked; s.Options.DesktopLearnSpecified=true;
                }
                Show(page - 1);
            };
            next.Click += (o, e) =>
            {
                try { Next(); }
                catch (Exception error) { s.Log.Write(error.ToString()); MessageBox.Show(this,error.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Warning); }
            };
            cancel.Click += (o, e) => Close();
            AcceptButton = next;

            body = new Panel { Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(D(20), D(14), D(20), D(8)) };
            Controls.Add(body);
            Controls.Add(bottom);
            Controls.Add(line);
            Controls.Add(top);
            FormClosing += OnClosing;
            Shown += (o, e) => { initialized = true; FitWorkingArea(); Show(s.Options.Passive ? PageInstallIndex : PageWelcomeIndex); };
            DpiChanged += (o, e) => BeginInvoke((Action)FitWorkingArea);
            ResumeLayout(true);
        }

        void FitWorkingArea()
        {
            var area = Screen.FromHandle(Handle).WorkingArea;
            int margin = D(12);
            int maxWidth = Math.Max(240, area.Width - margin * 2);
            int maxHeight = Math.Max(200, area.Height - margin * 2);
            MinimumSize = new Size(Math.Min(D(480), maxWidth), Math.Min(D(320), maxHeight));
            Size = new Size(Math.Min(Width, maxWidth), Math.Min(Height, maxHeight));
            Left = Math.Max(area.Left + margin, Math.Min(Left, area.Right - Width - margin));
            Top = Math.Max(area.Top + margin, Math.Min(Top, area.Bottom - Height - margin));
        }

        void OnClosing(object sender, FormClosingEventArgs e)
        {
            if (!busy || cts==null) return;
            if (MessageBox.Show(this, "Прервать подготовку? Если переключение уже начато, оно будет завершено.", Text,
                    MessageBoxButtons.YesNo, MessageBoxIcon.Warning) == DialogResult.Yes && cts != null)
                cts.Cancel();
            e.Cancel = true;
        }

        void SetHeader(string h, string sub)
        {
            header.Text = h;
            subHeader.Text = sub;
        }

        /// <summary>Абзац текста с переносом строк; top и left — в точках при 96 dpi.</summary>
        Label Para(string text, int top, int left = 0, Color? color = null)
        {
            var l = new Label { Left = body.Padding.Left + D(left), Top = body.Padding.Top + D(top), Width = BodyWidth - D(left) };
            if (color.HasValue) l.ForeColor = color.Value;
            body.Controls.Add(l);
            SetText(l, text);
            return l;
        }

        /// <summary>Текст абзаца и высота по нему (с переносом по ширине).</summary>
        static void SetText(Label l, string text)
        {
            l.Text = text;
            l.Height = TextRenderer.MeasureText(text.Length == 0 ? " " : text, l.Font, new Size(l.Width, int.MaxValue),
                TextFormatFlags.WordBreak).Height + 2;
        }

        /// <summary>Поставить элемент под предыдущим с отступом gap (в точках при 96 dpi).</summary>
        static T Below<T>(T c, Control prev, int gap, float scale) where T : Control
        {
            c.Top = BottomRelativeTo(prev, c.Parent) + (int)Math.Round(gap * scale);
            return c;
        }

        T Below<T>(T c, Control prev, int gap) where T : Control { return Below(c, prev, gap, scale); }

        static int BottomRelativeTo(Control control, Control parent)
        {
            int bottom = control.Bottom;
            Control current = control.Parent;
            while (current != parent && current != null)
            {
                bottom += current.Top;
                current = current.Parent;
            }
            if (current == null)
                throw new InvalidOperationException("Controls must share a parent or be in its child tree.");
            return bottom;
        }

        T PlaceIn<T>(Control parent, T c, int left, int top) where T : Control
        {
            c.Left = D(left);
            c.Top = D(top);
            parent.Controls.Add(c);
            return c;
        }

        T Place<T>(T c, int left, int top, int width = -1, int height = -1) where T : Control
        {
            c.Left = body.Padding.Left + D(left);
            c.Top = body.Padding.Top + D(top);
            if (width >= 0) c.Width = D(width);
            if (height >= 0) c.Height = D(height);
            body.Controls.Add(c);
            return c;
        }

        void Show(int p)
        {
            page = p;
            body.AutoScrollPosition = Point.Empty;
            body.Controls.Clear();
            back.Enabled = p > 0 && p < PageInstallIndex;
            next.Enabled = true;
            next.Text = "Далее >";
            cancel.Enabled = true;
            switch (p)
            {
                case PageWelcomeIndex: PageWelcome(); break;
                case PageAnalysisIndex: PageAnalysis(); break;
                case PageActionIndex: PageAction(); break;
                case PageModeIndex: PageMode(); break;
                case PageFoldersIndex: PageFolders(); break;
                case PageInstallIndex: PageInstall(); break;
                case PageDoneIndex: PageDone(); break;
            }
        }

        void Next()
        {
            switch (page)
            {
                case PageWelcomeIndex: Show(PageAnalysisIndex); break;
                case PageAnalysisIndex: Show(PageActionIndex); break;
                case PageActionIndex:
                    if (s.Report.Existing == null && s.Options.ActionSpecified && s.Options.Action != "install")
                    {
                        ExitCode = ExitCodes.Error;
                        ShowError("Действие «" + s.Options.Action + "» требует существующей установки MLCourse.");
                        return;
                    }
                    s.Options.Action = rbActionRepair.Checked ? "repair" : rbActionModify.Checked ? "modify"
                        : rbActionUninstall.Checked ? "uninstall" : "install";
                    s.Options.ActionSpecified = true;
                    if (s.Options.Action == "uninstall")
                    {
                        ExitCode = s.RunUninstallInteractive();
                        Close();
                        return;
                    }
                    Show(PageModeIndex);
                    break;
                case PageModeIndex:
                    if (rbExisting.Checked && cbPython.SelectedItem == null) return;
                    s.Options.Mode=rbExisting.Checked?"existing":"own";
                    s.Options.Python=rbExisting.Checked?((PythonInfo)cbPython.SelectedItem).Exe:null;
                    Show(PageFoldersIndex);
                    break;
                case PageFoldersIndex:
                    if (!BuildPlan()) return;
                    if (s.NeedsElevation(plan)) { Elevate(); return; }
                    Show(PageInstallIndex);
                    break;
                case PageDoneIndex:
                    if (chkLaunch != null && chkLaunch.Checked && s.Installed != null)
                        TryStart(s.Installed.LauncherExe, "learn");
                    Close();
                    break;
            }
        }

        // --- страницы ------------------------------------------------------------

        void PageWelcome()
        {
            string actionTitle = s.Options.Action == "repair" ? "Восстановление установки MLCourse"
                : s.Options.Action == "modify" ? "Изменение установки MLCourse"
                : "Установка MLCourse";
            SetHeader(actionTitle + " " + BuildVersion.Text, "Интерактивный курс машинного обучения");
            var about = Para("MLCourse открывается в браузере на этом компьютере. В программу входят основные занятия, "
                + "дополнительные темы и лабораторные работы. Для лекций есть режим «Демонстрация».\n\n"
                + "Установщик подготовит изолированное окружение Python, формулы, наборы данных и графики. "
                + "Проекты и прежние результаты сохраняются. У новой программы отдельный профиль без переноса оценок из dev5.\n\n"
                + "После запуска значок MLCourse в области уведомлений позволит вернуться в курс или завершить работу.", 0);
            var net = Para(s.IsLite
                    ? "Lite возьмёт проверенные пакеты из локальной папки, кэша или загрузит с PyPI. После установки интернет не требуется."
                    : "Offline содержит все необходимые пакеты. Установка и занятия доступны без интернета.", 0, 0, Color.DimGray);
            net.Top = about.Bottom + D(18);
            Para("Нажмите «Далее», чтобы продолжить.", 0, 0, Color.DimGray).Top = net.Bottom + D(6);
        }

        void PageAnalysis()
        {
            SetHeader("Проверка компьютера", "Поиск установленных версий MLCourse и Python");
            var summary = Para("Проверяю…", 0);
            var details = new TextBox
            {
                Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Both, WordWrap = false,
                BackColor = Color.White, Font = new Font("Consolas", 8.5f), Visible = false,
            };
            Place(details, 0, 0);
            details.Width = BodyWidth;
            details.Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right;
            var more = Place(new Button { Text = "Подробности", Visible = false, AutoSize = true }, 0, 0);
            more.Click += (o, e) =>
            {
                details.Visible = !details.Visible;
                more.Text = details.Visible ? "Скрыть подробности" : "Подробности";
            };
            Action fill = () =>
            {
                SetText(summary, Summary(s.Report));
                Below(more, summary, 10);
                Below(details, more, 8);
                details.Height = body.ClientSize.Height - body.Padding.Bottom - details.Top;
                details.Text = s.Report.Describe(s.IsLite).Replace("\n", "\r\n");
                more.Visible = true;
            };
            if (s.Report != null) { fill(); return; }
            next.Enabled = back.Enabled = false;
            busy = true;
            Task.Run(() => s.Analyze()).ContinueWith(t =>
            {
                if (IsDisposed) return;
                busy = false;
                back.Enabled = true;
                if (t.Exception != null)
                {
                    SetText(summary, "Не удалось проверить компьютер: " + t.Exception.InnerException.Message);
                    return;
                }
                fill();
                next.Enabled = true;
            }, TaskScheduler.FromCurrentSynchronizationContext());
        }

        void PageAction()
        {
            bool found = s.Report != null && s.Report.Existing != null;
            SetHeader("Действие", found
                ? "Выберите, что сделать с программой MLCourse"
                : "Установка ещё не найдена на этом компьютере");
            int top = 0;
            rbActionInstall = AddActionOption(found ? "Обновить MLCourse" : "Установить MLCourse",
                found ? "Подготовить и проверить новую версию, затем переключить запуск на неё."
                    : "Подготовить курс, примеры, среду Python и ярлыки.",
                top, true, s.Options.Action == "install", out top);
            rbActionRepair = AddActionOption("Восстановить текущую установку",
                "Переустановить выбранный профиль и сохранить текущие параметры и пользовательские папки.",
                top, found, s.Options.Action == "repair", out top);
            rbActionModify = AddActionOption("Изменить параметры установки",
                "Выбрать режим Python, папку данных и ярлыки.",
                top, found, s.Options.Action == "modify", out top);
            rbActionUninstall = AddActionOption("Удалить MLCourse",
                "Удалить программу и её ярлыки. Программы студентов, прогресс и результаты останутся.",
                top, found && !s.Report.Existing.Legacy, s.Options.Action == "uninstall", out top);
            if (!found && !(s.Options.ActionSpecified && s.Options.Action != "install"))
                Para("Существующей установки нет, поэтому доступны только установка и настройка нового профиля.", top + D(2), 0, Color.DimGray);
            if (found && s.Report.Existing.Legacy)
                Para("Найдена прежняя версия без мастера удаления. После обновления удаление станет доступно.", top, 0, Color.DimGray);
            next.Text = "Продолжить";
        }

        RadioButton AddActionOption(string title, string detail, int top, bool enabled, bool selected, out int nextTop)
        {
            var radio = Place(new RadioButton { Text = title, AutoSize = true, Enabled = enabled, Checked = selected }, 0, top);
            var note = Place(new Label { ForeColor = Color.DimGray }, 20, 0);
            Below(note, radio, 2);
            note.Width = BodyWidth - D(20);
            SetText(note, detail);
            nextTop = (int)Math.Ceiling((note.Bottom-body.Padding.Top)/scale) + 8;
            return radio;
        }

        /// <summary>Короткий понятный итог проверки (подробности — под кнопкой).</summary>
        string Summary(SystemReport r)
        {
            var lines = new List<string>();
            if (r.Existing != null)
                lines.Add("• Уже установлен MLCourse " + r.Existing.Version + " в папке " + r.ExistingDir + ".");
            var good = r.SuitablePythons.ToList();
            if (good.Count == 0)
                lines.Add("• Будет установлен собственный Python " + BuildVersion.Python + " — ничего дополнительно ставить не нужно.");
            else
                lines.Add("• Найден подходящий Python " + good[0].Version + ". Рекомендуем встроенный Python — "
                        + "он не зависит от того, что установлено в системе.");
            lines.Add(s.IsLite
                ? "• Lite проверит SHA-256 пакетов из кэша, указанного каталога или с PyPI."
                : "• Offline включает пакеты для автономной установки.");
            lines.Add("");
            lines.Add("Для новой версии подготовьте не менее 1 ГиБ свободного места.");
            return string.Join("\n", lines);
        }

        void PageMode()
        {
            SetHeader("Среда и вычисления", "Выберите интерпретатор Python для курса");
            var pythonChoices = Place(new Panel
            {
                Name = "pythonModeChoices", BackColor = Color.Transparent, TabStop = false,
            }, 0, 0);
            pythonChoices.Width = BodyWidth;
            rbOwn = PlaceIn(pythonChoices, new RadioButton
            {
                Text = "Собственный Python " + BuildVersion.Python + " (рекомендуется)",
                Font = new Font(BaseFont, FontStyle.Bold), Checked = true, AutoSize = true,
            }, 0, 0);
            var ownText = Below(PlaceIn(pythonChoices,new Label { Width=BodyWidth-D(20) },20,0),rbOwn,2);
            SetText(ownText,"Переносимый CPython 3.13 в каталоге программы. Он не меняет системные пакеты.");
            rbExisting = PlaceIn(pythonChoices,
                new RadioButton { Text = "Уже установленный Python", Font = new Font(BaseFont, FontStyle.Bold), AutoSize = true },
                0, (int)Math.Ceiling(ownText.Bottom / scale)+16);
            pythonChoices.Height = rbExisting.Bottom + D(2);

            var existingText = Below(Para("Подойдёт только CPython 3.13 x64. Пакеты ставятся в отдельное окружение.", 0, 20), rbExisting, 2);
            cbPython = Below(Place(new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList }, 20, 0), existingText, 8);
            cbPython.Width = BodyWidth - D(20);
            var info = Below(Para("", 0, 20, Color.DimGray), cbPython, 8);
            var suitable = s.Report.SuitablePythons.ToList();
            foreach (var p in suitable) cbPython.Items.Add(p);
            if (suitable.Count == 0)
            {
                rbExisting.Enabled = cbPython.Enabled = false;
                SetText(info, "Подходящий CPython 3.13 x64 не найден.");
            }
            else
            {
                cbPython.SelectedIndex = 0;
                Action showNotes = () =>
                {
                    var p = cbPython.SelectedItem as PythonInfo;
                    SetText(info, p == null ? "" : string.Join("\n", p.Notes));
                };
                cbPython.SelectedIndexChanged += (o, e) => { showNotes(); rbExisting.Checked = true; };
                showNotes();
            }
            bool restoring=s.Options.Action=="repair" && s.Report.Existing!=null;
            if (restoring)
            {
                s.Options.Mode=s.Report.Existing.Mode;
                s.Options.Python=s.Report.Existing.BasePython;
                s.Options.Dir=s.Report.ExistingDir;
                s.Options.UserDir=s.Report.Existing.UserDir;
                s.Options.DesktopMainSpecified=s.Options.DesktopLearnSpecified=false;
                s.Options.AllUsersSpecified=false;
            }
            string selectedMode = s.Options.Mode ?? (s.Report.Existing != null ? s.Report.Existing.Mode : "own");
            if (selectedMode == "existing" && suitable.Count > 0)
            {
                rbExisting.Checked = true;
                string chosen=s.Options.Python ?? (s.Report.Existing==null?null:s.Report.Existing.BasePython);
                if (!string.IsNullOrWhiteSpace(chosen))
                {
                    int existingIndex = suitable.FindIndex(p => string.Equals(p.Exe, chosen, StringComparison.OrdinalIgnoreCase));
                    if (existingIndex >= 0) cbPython.SelectedIndex = existingIndex;
                }
            }

            if (s.Report.Existing!=null && s.Report.Existing.AllUsers)
            {
                rbOwn.Checked=true; rbExisting.Enabled=false;
            }
            if (s.Options.Action=="repair")
                rbOwn.Enabled=rbExisting.Enabled=cbPython.Enabled=false;
            else
            {
                cbPython.Enabled=rbExisting.Checked;
                rbExisting.CheckedChanged+=(o,e)=>cbPython.Enabled=rbExisting.Checked;
            }
            var cpuNote=Below(Para("Модели работают на процессоре. Отдельная видеокарта не требуется. "
                + "Пакеты устанавливаются только для MLCourse.",0,0,Color.DimGray),info,20);
            if (s.IsLite)
            {
                var choose = Below(Place(new Button{Text="Локальные пакеты…",AutoSize=true},0,0),cpuNote,12);
                var source=Below(Para(s.Options.Source??"Если папка не выбрана, используются кэш и PyPI.",0,0,Color.DimGray),choose,4);
                choose.Click+=(o,e)=>{
                    using(var d=new FolderBrowserDialog{Description="Выберите каталог wheels с проверенными пакетами MLCourse"})
                        if(d.ShowDialog(this)==DialogResult.OK)
                        {
                            s.Options.Source=d.SelectedPath;
                            SetText(source,d.SelectedPath);
                        }
                };
            }
        }

        void PageFolders()
        {
            SetHeader("Папки и ярлыки", "Куда установить программу и где хранить данные пользователей");
            bool allUsers = s.Options.AllUsersSpecified ? s.Options.AllUsers :
                s.Report.Existing != null ? s.Report.Existing.AllUsers : s.Options.AllUsers;
            string defDir = s.Options.Dir ?? (s.Report.Existing != null ? s.Report.ExistingDir : InstallPlan.DefaultProgramDir(allUsers));
            int browseW = 96, gap = 8;
            int boxW = (int)Math.Round((BodyWidth - D(browseW + gap)) / scale);

            var l1 = Para("Папка программы", 0);
            tbDir = Below(Place(new TextBox { Text = defDir }, 0, 0, boxW), l1, 4);
            var bDir = Place(new Button { Text = "Обзор…", AutoSize = true, MinimumSize = new Size(D(96), D(30)) }, boxW + gap, 0, browseW);
            bDir.Top = tbDir.Top;
            bDir.Click += (o, e) => Browse(tbDir);
            var l2 = Below(Para("Данные пользователя (прогресс, проекты, результаты)", 0), bDir, 14);
            string defaultUserRoot = !string.IsNullOrWhiteSpace(s.Options.UserDir) ? s.Options.UserDir
                : s.Report.Existing != null && !string.IsNullOrWhiteSpace(s.Report.Existing.UserDir)
                    ? s.Report.Existing.UserDir : InstallRecord.DefaultUserDir();
            tbUser = Below(Place(new TextBox { Text = defaultUserRoot }, 0, 0, boxW), l2, 4);
            var bUser = Place(new Button { Text = "Обзор…", AutoSize = true, MinimumSize = new Size(D(96), D(30)) }, boxW + gap, 0, browseW);
            bUser.Top = tbUser.Top;
            bUser.Click += (o, e) => Browse(tbUser);

            chkAllUsers = Below(Place(new CheckBox { Text = "Для всех пользователей компьютера (нужны права администратора)", AutoSize = true, Checked = allUsers }, 0, 0), bUser, 16);
            bool desktopMain = s.Options.DesktopMainSpecified ? s.Options.DesktopMain : s.Report.Existing != null && s.Report.Existing.DesktopMain;
            bool desktopLearn = s.Options.DesktopLearnSpecified ? s.Options.DesktopLearn : s.Report.Existing != null && s.Report.Existing.DesktopLearn;
            chkDesktopMain = Below(Place(new CheckBox { Text = "Ярлык демонстраций на рабочем столе", AutoSize = true, Checked = desktopMain }, 0, 0), chkAllUsers, 6);
            chkDesktopLearn = Below(Place(new CheckBox { Text = "Ярлык интерактивного курса на рабочем столе", AutoSize = true, Checked = desktopLearn }, 0, 0), chkDesktopMain, 4);
            const string everyUser = "«Документы\\MLCourse» каждого пользователя";
            chkAllUsers.CheckedChanged += (o, e) =>
            {
                tbDir.Text = InstallPlan.DefaultProgramDir(chkAllUsers.Checked);
                tbUser.Enabled = bUser.Enabled = !chkAllUsers.Checked;
                tbUser.Text = chkAllUsers.Checked ? everyUser : InstallRecord.DefaultUserDir();
            };
            if (allUsers) { tbUser.Enabled = bUser.Enabled = false; tbUser.Text = everyUser; }
            var keepProgress = Below(Place(new RadioButton { Text = "Сохранить прогресс текущей программы",
                AutoSize = true, Checked = !s.Options.ResetProgress }, 0, 0), chkDesktopLearn, 14);
            resetProgress = Below(Place(new RadioButton { Text = "Сбросить прогресс текущей программы после установки",
                AutoSize = true, Checked = s.Options.ResetProgress }, 0, 0), keepProgress, 4);
            chkAllUsers.Enabled = s.Report.Existing==null && !s.Options.LocalLinks && rbOwn.Checked;
            chkAllUsers.CheckedChanged+=(o,e)=>{
                resetProgress.Enabled=!chkAllUsers.Checked;
                if (chkAllUsers.Checked) keepProgress.Checked=true;
            };
            resetProgress.Enabled=!allUsers;
            if (s.Report.Existing!=null) tbDir.Enabled=bDir.Enabled=false;
            if (s.Options.Action=="repair")
                tbDir.Enabled=bDir.Enabled=tbUser.Enabled=bUser.Enabled=chkDesktopLearn.Enabled=chkDesktopMain.Enabled=resetProgress.Enabled=false;
            var menuText = Below(Para("В меню «Пуск» появятся ярлыки курса, демонстраций, консоли, справочника, диагностики и удаления.", 0, 0, Color.DimGray), resetProgress, 12);
            if (s.Report.Existing != null)
                Below(Para("Найдена версия " + s.Report.Existing.Version + ". Прогресс dev5 останется отдельно. Для доступа к проектам оставьте прежнюю папку данных.",
                     0, 0, Color.DarkGreen), menuText, 8);
            next.Text = s.Options.Action == "repair" ? "Восстановить"
                : s.Options.Action == "modify" ? "Изменить" : "Установить";
        }

        void Browse(TextBox tb)
        {
            using (var d = new FolderBrowserDialog { SelectedPath = Directory.Exists(tb.Text) ? tb.Text : "" })
                if (d.ShowDialog(this) == DialogResult.OK) tb.Text = d.SelectedPath;
        }

        bool BuildPlan()
        {
            string dir = tbDir.Text.Trim();
            if (dir.Length == 0 || !Path.IsPathRooted(dir))
            {
                MessageBox.Show(this, "Укажите полный путь к папке программы.", Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return false;
            }
            bool sameAsExisting = s.Report.Existing != null && Engine.SameDirectory(dir, s.Report.ExistingDir);
            if (!sameAsExisting && Directory.Exists(dir) && Directory.EnumerateFileSystemEntries(dir).Any() && InstallRecord.Detect(dir)==null)
            {
                MessageBox.Show(this, "Папка " + dir + " не пуста. Выберите пустую или новую папку.", Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return false;
            }
            plan = new InstallPlan
            {
                OwnPython = rbOwn.Checked,
                Existing = rbExisting.Checked ? cbPython.SelectedItem as PythonInfo : null,
                ProgramDir = dir,
                AllUsers = chkAllUsers.Checked,
                UserDir = chkAllUsers.Checked ? null : NullIfDefault(tbUser.Text.Trim()),
                DesktopMain = chkDesktopMain.Checked,
                DesktopLearn = chkDesktopLearn.Checked,
                ResetProgress = resetProgress.Checked,
                ArpKeyName = s.Options.ArpKeyName,
                StartMenuOverride = s.Options.StartMenu,
                RegisterArp = !s.Options.NoArp,
                Quiet = s.Options.Quiet,
            };
            string actionError = s.ValidateAction(plan);
            if (actionError != null)
            {
                MessageBox.Show(this, actionError, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return false;
            }
            if (plan.ResetProgress)
            {
                string root = plan.UserDir ?? InstallRecord.DefaultUserDir();
                if (MessageBox.Show(this, "После установки сбросить зачёты, ответы и сохранённые результаты в папке\n"
                    + root + "?\n\nКод и файлы запусков сохранятся. Прежний прогресс останется в резервной копии.",
                    Text, MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                    return false;
            }
            // те же решения — в параметры (для повторного запуска с правами или полного установщика)
            s.Options.Mode = plan.OwnPython ? "own" : "existing";
            s.Options.Python = plan.Existing != null ? plan.Existing.Exe : null;
            s.Options.Dir = plan.ProgramDir;
            s.Options.UserDir = plan.UserDir;
            s.Options.AllUsers = plan.AllUsers;
            s.Options.AllUsersSpecified = true;
            s.Options.DesktopMain = plan.DesktopMain;
            s.Options.DesktopLearn = plan.DesktopLearn;
            s.Options.ResetProgress = false;
            return true;
        }

        static string NullIfDefault(string dir)
        {
            return string.Equals(dir, InstallRecord.DefaultUserDir(), StringComparison.OrdinalIgnoreCase) ? null : dir;
        }

        static string NullIfDefaultPath(string path)
        {
            return string.IsNullOrWhiteSpace(path) ? null : Path.GetFullPath(path);
        }

        void Elevate()
        {
            try
            {
                Process.Start(new ProcessStartInfo(Assembly.GetExecutingAssembly().Location, s.Options.ToArgs(false, true))
                { UseShellExecute = true, Verb = "runas" });
                ExitCode = ExitCodes.Ok;
                Close();
            }
            catch (System.ComponentModel.Win32Exception)
            {
                MessageBox.Show(this, "Без прав администратора можно поставить MLCourse только для себя.",
                                Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
        }

        void BuildInstallView()
        {
            SetHeader("Установка", "Подготовка и проверка среды до переключения ярлыков MLCourse");
            back.Enabled = next.Enabled = false;
            stage = Place(new Label { Text = "Подготовка…", AutoEllipsis = true }, 0, 0, -1, 22);
            stage.Width = BodyWidth;
            bar = Place(new ProgressBar(), 0, 26, -1, 20);
            bar.Width = BodyWidth;
            logBox = Place(new TextBox
            {
                Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical,
                BackColor = Color.White, Font = new Font("Consolas", 8.5f),
            }, 0, 56);
            logBox.Width = BodyWidth;
            logBox.Height = Math.Max(D(80), BodyHeight - D(56));
            logBox.Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right;
            bar.Anchor = stage.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right;
        }

        void PageInstall()
        {
            BuildInstallView();
            Action<string> onLine = text => { if (IsHandleCreated) BeginInvoke((Action)(() => logBox.AppendText(text + "\r\n"))); };
            s.Log.Line += onLine;
            busy = true;
            cts = new CancellationTokenSource();
            var token = cts.Token;
            Task.Run(() =>
            {
                if (s.Report == null) s.Analyze();
                if (plan == null)
                {
                    string err;
                    plan = s.PlanFromOptions(out err);
                    if (plan == null) throw new InvalidOperationException(err);
                }
                string actionError = s.ValidateAction(plan);
                if (actionError != null) throw new InvalidOperationException(actionError);
                return s.Install(plan, (pct, text) => BeginInvoke((Action)(() => { bar.Value = Math.Min(100, pct); stage.Text = text; })), token);
            }, token).ContinueWith(t =>
            {
                busy = false;
                s.Log.Line -= onLine;
                if (t.IsCanceled || (t.Exception != null && t.Exception.InnerException is OperationCanceledException))
                {
                    ExitCode = ExitCodes.Cancelled;
                    Close();
                    return;
                }
                if (t.Exception != null)
                {
                    var e = t.Exception.InnerException;
                    ExitCode = ExitCodes.Error;
                    ShowError(e.Message);
                    return;
                }
                ExitCode = ExitCodes.Ok;
                Show(PageDoneIndex);
            }, TaskScheduler.FromCurrentSynchronizationContext());
        }

        void ShowError(string message)
        {
            SetHeader("Установка не удалась", "Действующая установка и пользовательские данные сохранены");
            body.AutoScrollPosition = Point.Empty;
            body.Controls.Clear();
            string logCopy = s.Log.Path;
            Para(message + "\n\nПодробности в журнале:\n" + logCopy, 0);
            if (cts!=null)
            {
                var retry=Below(Place(new Button {Text="Вернуться к настройкам",AutoSize=true},0,0),body.Controls.OfType<Label>().Last(),14);
                retry.Click+=(o,e)=> { ExitCode=ExitCodes.Cancelled; Show(PageModeIndex); };
            }
            next.Text = "Закрыть";
            next.Enabled = true;
            back.Enabled = false;
            page = PageDoneIndex;
            chkLaunch = null;
        }

        void PageDone()
        {
            SetHeader("MLCourse установлен", "Всё готово");
            string user = s.Installed != null ? s.Installed.ResolveUserDir() : "";
            var done = Para("MLCourse " + BuildVersion.Text + " установлен.\n\n"
                + "• Папка программы — " + s.Installed.ProgramDir + "\n"
                + "• Данные — " + (s.Installed.AllUsers ? "Документы каждого пользователя" : user) + "\n"
                + "• Python — " + (s.Installed.Mode=="own"?"встроенный":"отдельное виртуальное окружение") + "\n\n"
                + "Открыть курс можно через меню «Пуск». После закрытия вкладки значок MLCourse остаётся в области уведомлений, "
                + "иногда под стрелкой рядом с часами. Для выхода выберите «Завершить»."
                + (plan == null || plan.ResetMessage == null ? "" : "\n" + plan.ResetMessage), 0);
            chkLaunch = Below(Place(new CheckBox { Text = "Открыть интерактивный курс", AutoSize = true, Checked = !s.Options.Passive }, 0, 0), done, 16);
            next.Text = "Готово";
            back.Enabled = false;
            cancel.Enabled = false;
        }

        static void TryStart(string exe, string args)
        {
            try { Process.Start(new ProcessStartInfo(exe, args) { UseShellExecute = false }); } catch (Exception) { }
        }

    }
}
