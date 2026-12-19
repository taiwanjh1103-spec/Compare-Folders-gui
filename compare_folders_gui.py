# -*- coding: utf-8 -*-
"""
比对资料夹 A 与资料夹 B：找出 A 中有、但 B 中没有的文件（Tkinter 图形界面）
无需安装任何第三方套件，直接使用 Python 内建库运行。
"""

import os
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


IGNORE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}


def collect_files(folder: str, recursive: bool, ignore_hidden: bool) -> dict[str, str]:
    """返回 {相对路径(正斜杠): 绝对路径}"""
    result: dict[str, str] = {}
    base = os.path.abspath(folder)
    if recursive:
        for root, _, files in os.walk(base):
            for name in files:
                if ignore_hidden and (name.startswith(".") or name in IGNORE_NAMES):
                    continue
                abs_path = os.path.join(root, name)
                rel_path = os.path.relpath(abs_path, base).replace("\\", "/")
                result[rel_path] = abs_path
    else:
        for name in os.listdir(base):
            abs_path = os.path.join(base, name)
            if not os.path.isfile(abs_path):
                continue
            if ignore_hidden and (name.startswith(".") or name in IGNORE_NAMES):
                continue
            result[name] = abs_path
    return result


def format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


class FolderCompareApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("资料夹差异比对工具（A 有 B 无）")
        self.root.geometry("820x560")
        self.root.minsize(680, 440)

        self.var_a = tk.StringVar()
        self.var_b = tk.StringVar()
        self.var_recursive = tk.BooleanVar(value=True)
        self.var_ignore_hidden = tk.BooleanVar(value=True)
        self.var_status = tk.StringVar(value="请选择资料夹 A 和资料夹 B，然后点击“开始比对”。")

        self.missing_items: list[tuple[str, str, int]] = []  # (rel_path, abs_path_in_a, size)
        self._build_ui()

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        # 资料夹选择区
        path_frame = ttk.LabelFrame(main, text="选择要比对的资料夹", padding=10)
        path_frame.pack(fill=tk.X)
        path_frame.columnconfigure(1, weight=1)

        ttk.Label(path_frame, text="资料夹 A（来源）：").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Entry(path_frame, textvariable=self.var_a).grid(row=0, column=1, sticky=tk.EW, padx=6, pady=4)
        ttk.Button(path_frame, text="浏览...", command=lambda: self._browse(self.var_a)).grid(row=0, column=2, pady=4)

        ttk.Label(path_frame, text="资料夹 B（对照）：").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Entry(path_frame, textvariable=self.var_b).grid(row=1, column=1, sticky=tk.EW, padx=6, pady=4)
        ttk.Button(path_frame, text="浏览...", command=lambda: self._browse(self.var_b)).grid(row=1, column=2, pady=4)

        # 选项与按钮区
        opt_frame = ttk.Frame(main, padding=(0, 8))
        opt_frame.pack(fill=tk.X)

        ttk.Checkbutton(opt_frame, text="包含子资料夹（按相对路径比对）", variable=self.var_recursive).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(opt_frame, text="忽略隐藏文件与系统杂档（.DS_Store / Thumbs.db）", variable=self.var_ignore_hidden).pack(side=tk.LEFT)
        ttk.Button(opt_frame, text="开始比对", command=self.run_compare).pack(side=tk.RIGHT)
        ttk.Button(opt_frame, text="互换 A/B", command=self.swap_folders).pack(side=tk.RIGHT, padx=(0, 8))

        # 结果列表
        list_frame = ttk.LabelFrame(main, text="A 资料夹有、但 B 资料夹没有的文件", padding=8)
        list_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("index", "path", "size")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="extended")
        self.tree.heading("index", text="#")
        self.tree.heading("path", text="相对路径 / 文件名")
        self.tree.heading("size", text="大小")
        self.tree.column("index", width=55, anchor=tk.CENTER, stretch=False)
        self.tree.column("path", width=600, anchor=tk.W)
        self.tree.column("size", width=100, anchor=tk.E, stretch=False)

        vsb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        hsb = ttk.Scrollbar(list_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky=tk.NSEW)
        vsb.grid(row=0, column=1, sticky=tk.NS)
        hsb.grid(row=1, column=0, sticky=tk.EW)
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)

        # 底部操作区
        action_frame = ttk.Frame(main, padding=(0, 8, 0, 0))
        action_frame.pack(fill=tk.X)

        ttk.Button(action_frame, text="复制清单", command=self.copy_list).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(action_frame, text="导出 TXT", command=self.export_txt).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(action_frame, text="复制这些缺失文件到...", command=self.copy_missing_files).pack(side=tk.LEFT)

        status_label = ttk.Label(main, textvariable=self.var_status, foreground="#333333", padding=(0, 6, 0, 0))
        status_label.pack(fill=tk.X, anchor=tk.W)

    def _browse(self, target_var: tk.StringVar) -> None:
        chosen = filedialog.askdirectory()
        if chosen:
            target_var.set(chosen)

    def swap_folders(self) -> None:
        a, b = self.var_a.get(), self.var_b.get()
        self.var_a.set(b)
        self.var_b.set(a)

    def run_compare(self) -> None:
        folder_a = self.var_a.get().strip()
        folder_b = self.var_b.get().strip()

        if not folder_a or not os.path.isdir(folder_a):
            messagebox.showwarning("提示", "请选择有效的资料夹 A。")
            return
        if not folder_b or not os.path.isdir(folder_b):
            messagebox.showwarning("提示", "请选择有效的资料夹 B。")
            return

        recursive = self.var_recursive.get()
        ignore_hidden = self.var_ignore_hidden.get()

        try:
            files_a = collect_files(folder_a, recursive, ignore_hidden)
            files_b = collect_files(folder_b, recursive, ignore_hidden)
        except OSError as exc:
            messagebox.showerror("读取失败", f"读取资料夹时发生错误：\n{exc}")
            return

        missing_keys = sorted(set(files_a.keys()) - set(files_b.keys()))
        self.missing_items.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)

        for idx, rel in enumerate(missing_keys, start=1):
            abs_a = files_a[rel]
            try:
                sz = os.path.getsize(abs_a)
            except OSError:
                sz = 0
            self.missing_items.append((rel, abs_a, sz))
            self.tree.insert("", tk.END, values=(idx, rel, format_size(sz)))

        self.var_status.set(
            f"比对完成：A 共 {len(files_a)} 个文件，B 共 {len(files_b)} 个文件；"
            f"A 有但 B 没有的共 {len(missing_keys)} 个。"
        )

    def copy_list(self) -> None:
        if not self.missing_items:
            messagebox.showinfo("提示", "目前没有可复制的缺失文件清单。")
            return
        text = "\n".join(rel for rel, _, _ in self.missing_items)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.var_status.set(f"已将 {len(self.missing_items)} 条文件路径复制到剪贴板。")

    def export_txt(self) -> None:
        if not self.missing_items:
            messagebox.showinfo("提示", "目前没有可导出的缺失文件清单。")
            return
        save_path = filedialog.asksaveasfilename(
            title="导出缺失文件清单",
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
            initialfile="A有B无_文件清单.txt",
        )
        if not save_path:
            return
        try:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(f"资料夹 A：{self.var_a.get()}\n")
                f.write(f"资料夹 B：{self.var_b.get()}\n")
                f.write(f"A 有但 B 没有的文件数：{len(self.missing_items)}\n")
                f.write("-" * 50 + "\n")
                for rel, _, sz in self.missing_items:
                    f.write(f"{rel} ({format_size(sz)})\n")
            messagebox.showinfo("成功", f"已导出至：\n{save_path}")
        except OSError as exc:
            messagebox.showerror("导出失败", f"写入文件失败：\n{exc}")

    def copy_missing_files(self) -> None:
        if not self.missing_items:
            messagebox.showinfo("提示", "目前没有缺失文件可复制。")
            return
        dest_root = filedialog.askdirectory(title="选择要将缺失文件复制到的目标资料夹")
        if not dest_root:
            return
        copied = 0
        try:
            for rel, abs_a, _ in self.missing_items:
                target = os.path.join(dest_root, rel.replace("/", os.sep))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(abs_a, target)
                copied += 1
            messagebox.showinfo("完成", f"已成功复制 {copied} 个文件到：\n{dest_root}")
        except OSError as exc:
            messagebox.showerror("复制失败", f"复制文件时发生错误：\n{exc}")


def main() -> None:
    root = tk.Tk()
    FolderCompareApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()