import json
from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import patch
from program_assistant import Launcher, Shortcut, Store, decode, launch

class Acceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = Path("qa-profile")
        self.tmp.mkdir(exist_ok=True)
    def test_legacy_and_validation(self):
        old = '[["工具", "C:/test.exe", "", false, true]]'
        self.assertEqual(decode(old), [Shortcut("工具","C:/test.exe","",False,True)])
        for value in [None,{},[["x",123,"",False,False]],[["x","test.exe","",0,False]]]:
            with self.assertRaises(ValueError): decode(json.dumps(value))
    def test_missing_file_not_started(self):
        with patch("program_assistant.subprocess.Popen") as start:
            with self.assertRaises(ValueError): launch(Shortcut("missing",str(self.tmp/"nothing.exe")))
            start.assert_not_called()
    def test_native_button_flow(self):
        store=Store(self.tmp)
        store.replace([])
        root=tk.Tk()
        try:
            clip=[]
            root.clipboard_clear=clip.clear
            root.clipboard_append=clip.append
            root.clipboard_get=lambda: ''.join(clip)
            ran=[]; ui=Launcher(root,store,ran.append)
            root.update()
            self.assertIn("共 0", ui.status.get())
            self.assertTrue(all(b.cget("image") for b in ui.actions.values()))
            ui.actions["add"].invoke()
            root.update()
            dialog=[w for w in root.winfo_children() if isinstance(w,tk.Toplevel)][0]
            self.assertEqual(dialog.title(),"新增捷徑")
            dialog.destroy()
            ui.actions["photo"].invoke()
            root.update()
            dialog=[w for w in root.winfo_children() if isinstance(w,tk.Toplevel)][0]
            self.assertEqual(dialog.title(),"背景設定")
            dialog.destroy()
            demo=Shortcut("示範","C:/synthetic.exe")
            store.replace([demo,demo]); ui.render(); root.update()
            row=next(w for w in ui.rows.winfo_children() if isinstance(w,tk.Frame) and any(isinstance(c,tk.Button) for c in w.winfo_children()))
            b=next(c for c in row.winfo_children() if isinstance(c,tk.Button) and c.cget("text")=="開啟")
            b.invoke(); self.assertEqual(ran,[demo])
            ui.actions["export"].invoke();self.assertEqual(decode(root.clipboard_get()),[demo,demo])
            with patch.object(ui,"confirm",return_value=False):ui.remove(0)
            self.assertEqual(len(store.apps),2)
            with patch.object(ui,"confirm",return_value=True):ui.remove(0)
            self.assertEqual(Store(self.tmp).apps,[demo])
            root.clipboard_clear(); root.clipboard_append('{"invalid":true}')
            ui.actions["import"].invoke()
            self.assertIn("無法匯入",ui.status.get()); self.assertEqual(Store(self.tmp).apps,[demo])
            root.clipboard_clear();root.clipboard_append('[]')
            with patch.object(ui,"confirm",return_value=True):ui.actions["import"].invoke()
            self.assertEqual(Store(self.tmp).apps,[])
        finally: root.destroy()
