"""Local Windows shortcut organizer. Existing list-format apps.json is supported."""
from dataclasses import dataclass, asdict
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageOps, ImageTk

NAVY, BG, WHITE, INK, MUTED, TEAL, RED = "#132238", "#edf2f8", "#ffffff", "#142238", "#4e6075", "#08776f", "#a72533"
FONT = "Microsoft JhengHei UI"
ICON = "Segoe MDL2 Assets"
GLYPHS = {"add":"\ue710","import":"\ue8b5","export":"\ue8a7","photo":"\ue91b","folder":"\ue8b7","run":"\ue768","remove":"\ue74d","app":"\ue7b8","warn":"\ue783","back":"\ue777"}
EXTENSIONS = {".exe", ".com", ".py", ".pyw", ".bat", ".cmd", ".lnk", ".ps1"}

@dataclass(frozen=True)
class Shortcut:
    name: str
    target: str
    directory: str = ""
    command_prompt: bool = False
    new_console: bool = False

def decode(raw):
    data = json.loads(raw)
    if not isinstance(data, list) or len(data) > 2000:
        raise ValueError("設定必須是捷徑清單（最多 2000 筆）。")
    items = []
    for item in data:
        if isinstance(item, dict):
            item = [item.get(k, default) for k, default in zip(
                ("name", "target", "directory", "command_prompt", "new_console"), ("","","",False,False))]
        if not isinstance(item, (list, tuple)) or len(item) != 5:
            raise ValueError("捷徑格式不正確。")
        name, target, folder, cmd, console = item
        if (not all(isinstance(x, str) and not any(ord(c) < 32 for c in x) for x in (name,target,folder))
                or not name.strip() or not target.strip() or type(cmd) is not bool or type(console) is not bool):
            raise ValueError("捷徑名稱、路徑或選項不正確。")
        items.append(Shortcut(name.strip(),target.strip(),folder.strip(),cmd,console))
    return items

def atomic_write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(value)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

class Store:
    def __init__(self, folder):
        self.folder = folder
        self.apps = []
        self.background = ""
        self.error = ""
        try:
            self.apps = decode((folder / "apps.json").read_text("utf-8-sig"))
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as exc:
            self.error = f"原捷徑清單無法讀取，檔案未變更：{exc}"
        try:
            self.background = (folder / "config.txt").read_text("utf-8-sig").strip()
        except (OSError, ValueError):
            pass

    def replace(self, apps):
        if self.error:
            raise ValueError("原捷徑檔案有誤，請先備份或改用其他資料資料夾。")
        atomic_write(self.folder / "apps.json", json.dumps(
            [[a.name,a.target,a.directory,a.command_prompt,a.new_console] for a in apps], ensure_ascii=False, indent=2))
        self.apps = apps

    def set_background(self, path):
        atomic_write(self.folder / "config.txt", path)
        self.background = path

def launch(item):
    target = Path(item.target).expanduser().resolve()
    cwd = Path(item.directory).expanduser().resolve() if item.directory else target.parent
    if not target.is_file() or not cwd.is_dir():
        raise ValueError("找不到程式或工作資料夾，請檢查捷徑路徑。")
    ext = target.suffix.lower()
    if ext not in EXTENSIONS:
        raise ValueError("不支援這種檔案。")
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if item.new_console else 0
    if ext == ".lnk" and not item.command_prompt:
        os.startfile(str(target), cwd=str(cwd))
        return
    if ext in {".cmd",".bat"} or (item.command_prompt and ext in {".exe",".com"}):
        if any(c in str(target) for c in ('"', '%', '!', '&', '|', '<', '>', '^')):
            raise ValueError("命令提示字元模式不接受這個路徑中的特殊字元。")
        # /D suppresses any system AutoRun; target is an existing, user-chosen file.
        command = f'cmd.exe /D /V:OFF /S /C ""{target}""'
    elif ext in {".py",".pyw"}:
        command = [sys.executable, str(target)]
    elif ext == ".ps1":
        command = ["powershell.exe","-NoProfile","-File",str(target)]
    else:
        command = [str(target)]
    subprocess.Popen(command, cwd=str(cwd), creationflags=flags, shell=False)

class Launcher:
    def __init__(self, root, store, run=launch):
        self.root, self.store, self.run = root, store, run
        self.status = tk.StringVar()
        self.banner = None
        self.actions = {}
        root.title("程式助手")
        root.geometry("800x510")
        root.minsize(650,400)
        root.config(bg=BG)
        header = tk.Frame(root,bg=NAVY,padx=22,pady=13); header.pack(fill="x")
        self.icon(header,"app",NAVY,WHITE,19).pack(side="left",padx=(0,10))
        self.label(header,"程式助手",NAVY,WHITE,18,True).pack(side="left")
        self.label(header,"   │   本機捷徑管理",NAVY,"#c6d5e5",11).pack(side="left")
        bar = tk.Frame(root,bg=BG,padx=18,pady=12); bar.pack(fill="x")
        for key,label,fn in (("add","新增捷徑",self.add),("import","匯入",self.import_items),
                             ("export","匯出",self.export_items),("photo","背景",self.background)):
            b = self.button(bar,label,fn,key,TEAL if key=="add" else WHITE)
            b.pack(side="left",padx=(0,8)); self.actions[key]=b
        shell = tk.Frame(root,bg=WHITE,highlightbackground="#d4dfeb",highlightthickness=1)
        shell.pack(fill="both",expand=True,padx=18,pady=(0,10))
        self.canvas=tk.Canvas(shell,bg=WHITE,highlightthickness=0)
        scrollbar=tk.Scrollbar(shell,command=self.canvas.yview); scrollbar.pack(side="right",fill="y")
        self.canvas.pack(side="left",expand=True,fill="both")
        self.rows=tk.Frame(self.canvas,bg=WHITE)
        wid=self.canvas.create_window(0,0,window=self.rows,anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.rows.bind("<Configure>",lambda e:self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",lambda e:self.canvas.itemconfigure(wid,width=e.width))
        self.canvas.bind("<MouseWheel>",lambda e:self.canvas.yview_scroll(-int(e.delta/120),"units"))
        self.footer=tk.Label(root,textvariable=self.status,font=(FONT,10),bg=BG,fg=MUTED,anchor="w",justify="left",padx=18,pady=8,wraplength=620)
        self.footer.pack(fill="x")
        root.bind("<Control-n>",lambda _:self.add())
        self.render()
        if store.error:self.say(store.error,True)

    def icon(self,parent,kind,bg=WHITE,fg=TEAL,size=12):
        return tk.Label(parent,text=GLYPHS[kind],font=(ICON,size),bg=bg,fg=fg)
    def label(self,parent,value,bg=WHITE,fg=INK,size=11,bold=False):
        return tk.Label(parent,text=value,bg=bg,fg=fg,font=(FONT,size,"bold" if bold else "normal"))
    def button(self,parent,text,callback,kind=None,bg=WHITE):
        fg=INK if bg==WHITE else WHITE
        btn=tk.Button(parent,text=text,command=callback,bg=bg,fg=fg,activebackground="#dce7ee",
                      activeforeground=INK,font=(FONT,10,"bold"),padx=10,pady=5,relief="solid",
                      bd=1,highlightcolor=TEAL,cursor="hand2",takefocus=True)
        if kind:
            # Rasterize actual system icon font and retain an accessible text label.
            try:
                from PIL import ImageDraw, ImageFont
                font=ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts"/"segmdl2.ttf"),14)
                pic=Image.new("RGBA",(19,18)); ImageDraw.Draw(pic).text((1,1),GLYPHS[kind],font=font,fill=fg)
                btn.icon_img=ImageTk.PhotoImage(pic);btn.configure(image=btn.icon_img,compound="left")
            except (OSError, KeyError): pass
        return btn

    def say(self,text,error=False):
        self.footer.config(fg=RED if error else MUTED)
        self.status.set(text)

    def render(self):
        for w in self.rows.winfo_children(): w.destroy()
        if self.store.background:
            try:
                with Image.open(self.store.background) as src:
                    self.banner=ImageTk.PhotoImage(ImageOps.fit(src,(760,84)))
                tk.Label(self.rows,image=self.banner,bg=WHITE).pack(fill="x")
            except (OSError,ValueError): pass
        if not self.store.apps:
            self.icon(self.rows,"folder",size=34).pack(pady=(40,10))
            self.label(self.rows,"還沒有捷徑",size=20,bold=True).pack()
            self.label(self.rows,"新增一個常用程式或腳本，之後一鍵開啟。",fg=MUTED).pack(pady=10)
            self.button(self.rows,"新增第一個捷徑",self.add,"add",TEAL).pack(pady=(0,20))
        for i,item in enumerate(self.store.apps):
            row=tk.Frame(self.rows,bg=WHITE,padx=14,pady=9);row.pack(fill="x")
            (self.icon(row,"app",size=19)).pack(side="left",padx=(0,12))
            self.button(row,"移除",lambda i=i:self.remove(i),"remove").pack(side="right",padx=(8,0))
            self.button(row,"開啟",lambda i=i:self.open(i),"run",TEAL).pack(side="right")
            labels=tk.Frame(row,bg=WHITE);labels.pack(fill="x",expand=True,side="left")
            self.label(labels,item.name,bold=True).pack(anchor="w")
            self.label(labels,item.target,fg=MUTED,size=9).pack(anchor="w")
            tk.Frame(self.rows,bg="#e1e8f0",height=1).pack(fill="x",padx=14)
        self.say(f"就緒，共 {len(self.store.apps)} 個捷徑")

    def dialog(self,title):
        win=tk.Toplevel(self.root,bg=WHITE);win.title(title);win.transient(self.root);win.grab_set()
        win.bind("<Escape>",lambda _:win.destroy());win.minsize(410,120)
        body=tk.Frame(win,bg=WHITE,padx=18,pady=15);body.pack(fill="both",expand=True)
        self.label(body,title,size=16,bold=True).pack(anchor="w",pady=(0,10))
        return win,body

    def confirm(self,title,detail,action,color=TEAL,kind=None):
        win,body=self.dialog(title)
        if kind:self.icon(body,kind,fg=color,size=22).pack(anchor="w")
        tk.Label(body,text=detail,bg=WHITE,fg=INK,font=(FONT,11),wraplength=380,justify="left").pack(anchor="w")
        controls=tk.Frame(body,bg=WHITE);controls.pack(anchor="e",pady=(16,0))
        self.button(controls,"取消",win.destroy).pack(side="left",padx=(0,8))
        confirm=self.button(controls,action,lambda:(setattr(win,"approved",True),win.destroy()),bg=color)
        confirm.pack(side="left")
        win.wait_window()
        return getattr(win,"approved",False)

    def add(self):
        win,body=self.dialog("新增捷徑")
        form=tk.Frame(body,bg=WHITE);form.pack(fill="x");form.columnconfigure(1,weight=1)
        values=[tk.StringVar() for _ in range(3)]
        def browse(v,picker):
            chosen=picker(parent=win)
            if chosen:v.set(chosen)
        for i,label in enumerate(("名稱","程式或腳本","工作資料夾")):
            self.label(form,label,bold=True).grid(row=i,column=0,sticky="w",padx=(0,8),pady=6)
            entry=tk.Entry(form,textvariable=values[i],width=46,font=(FONT,11));entry.grid(row=i,column=1,sticky="ew",pady=6)
            if i==0:entry.focus_set()
            if i:self.button(form,"瀏覽",lambda v=values[i],picker=filedialog.askopenfilename if i==1 else filedialog.askdirectory:browse(v,picker),"folder").grid(row=i,column=2,padx=(7,0))
        flags=[tk.BooleanVar() for _ in range(2)]
        for label,v in zip(("使用命令提示字元","開新主控台"),flags):
            tk.Checkbutton(body,text=label,variable=v,bg=WHITE,fg=INK,font=(FONT,10),anchor="w").pack(fill="x",pady=3)
        error=tk.StringVar();tk.Label(body,textvariable=error,bg=WHITE,fg=RED,font=(FONT,10)).pack(anchor="w")
        def save():
            try:
                item=decode(json.dumps([[*(v.get() for v in values),*(v.get() for v in flags)]]))[0]
                if not Path(item.target).is_file() or Path(item.target).suffix.lower() not in EXTENSIONS:
                    raise ValueError("請選擇有效的程式、腳本或捷徑。")
                if item.directory and not Path(item.directory).is_dir():
                    raise ValueError("工作資料夾不存在。")
                self.store.replace([*self.store.apps,item])
            except (ValueError,OSError) as exc:
                error.set(str(exc));return
            win.destroy();self.render();self.say(f"已新增：{item.name}")
        foot=tk.Frame(body,bg=WHITE);foot.pack(anchor="e",pady=(8,0))
        self.button(foot,"取消",win.destroy).pack(side="left",padx=(0,8))
        self.button(foot,"新增",save,"add",TEAL).pack(side="left")
        win.bind("<Return>",lambda _:save())

    def open(self,i):
        item=self.store.apps[i]
        try:self.run(item);self.say(f"已啟動：{item.name}")
        except (OSError,ValueError) as exc:self.say(f"無法開啟「{item.name}」：{exc}",True)

    def remove(self,i):
        item=self.store.apps[i]
        if self.confirm("移除捷徑？",f"確定移除「{item.name}」？只會移除捷徑，不會刪除原始檔案。","移除捷徑",RED,"remove"):
            try:self.store.replace(self.store.apps[:i]+self.store.apps[i+1:]);self.render();self.say(f"已移除：{item.name}")
            except (OSError,ValueError) as exc:self.say(str(exc),True)

    def export_items(self):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(json.dumps([asdict(a) for a in self.store.apps],ensure_ascii=False,indent=2))
            self.root.update_idletasks()
            self.say("設定已匯出到剪貼簿。")
        except tk.TclError as exc:self.say(f"無法寫入剪貼簿：{exc}",True)

    def import_items(self):
        try:
            items=decode(self.root.clipboard_get())
            if not self.confirm("匯入剪貼簿設定？",f"找到 {len(items)} 個格式正確的捷徑。匯入會取代現有清單，不會執行任何檔案。","匯入設定",kind="import"):return
            self.store.replace(items);self.render();self.say(f"已匯入 {len(items)} 個捷徑。")
        except (ValueError,OSError,tk.TclError) as exc:self.say(f"無法匯入：{exc}",True)

    def background(self):
        win,body=self.dialog("背景設定")
        current=tk.StringVar(value=self.store.background or "目前使用預設背景")
        tk.Label(body,textvariable=current,bg=WHITE,fg=MUTED,font=(FONT,10),wraplength=400).pack(anchor="w")
        def change(path):
            try:
                if path:
                    with Image.open(path) as pic:pic.verify()
                self.store.set_background(path);self.render();current.set(path or "目前使用預設背景")
            except (OSError,ValueError) as exc:current.set(f"無法載入圖片：{exc}")
        def select():
            p=filedialog.askopenfilename(parent=win,title="選擇背景圖片",filetypes=[("圖片","*.png *.jpg *.jpeg *.webp")])
            if p:change(p)
        row=tk.Frame(body,bg=WHITE);row.pack(anchor="e",pady=(16,0))
        for text,callback,kind in (("選擇圖片",select,"photo"),("還原預設",lambda:change(""),"back"),("關閉",win.destroy,None)):
            self.button(row,text,callback,kind).pack(side="left",padx=4)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir",type=Path,default=Path.cwd())
    args=p.parse_args()
    root=tk.Tk()
    Launcher(root,Store(args.data_dir))
    root.mainloop()

if __name__=="__main__":main()
