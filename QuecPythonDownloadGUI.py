import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText


class DownloadApp:
    def __init__(self, root):
        self.root = root
        self.process = None
        self.stopping = False
        self.closing = False
        self.succeeded = False
        self.failed = False
        self.events = queue.Queue()
        root.title('QuecPython Production Download')
        root.geometry('1000x680')
        root.minsize(760, 480)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('TButton', padding=8)
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='QuecPython Firmware Download', font=('Segoe UI', 18, 'bold')).pack(anchor='w')
        row = ttk.Frame(frame)
        row.pack(fill='x', pady=(18, 8))
        ttk.Label(row, text='Firmware:').pack(side='left', padx=(0, 10))
        self.firmware = tk.StringVar()
        self.path_entry = ttk.Entry(row, textvariable=self.firmware)
        self.path_entry.pack(side='left', fill='x', expand=True)
        self.browse = ttk.Button(row, text='Chọn file...', command=self.select_file)
        self.browse.pack(side='left', padx=(8, 0))
        controls = ttk.Frame(frame)
        controls.pack(fill='x', pady=8)
        ttk.Label(controls, text='Cổng COM:').pack(side='left')
        self.port = tk.StringVar(value='Tự động')
        self.ports = ttk.Combobox(controls, textvariable=self.port, width=18, state='readonly')
        self.ports.pack(side='left', padx=8)
        self.refresh = ttk.Button(controls, text='Làm mới', command=self.refresh_ports)
        self.refresh.pack(side='left')
        ttk.Label(controls, text='Baudrate:').pack(side='left', padx=(18, 8))
        self.baud = tk.StringVar(value='115200')
        self.baud_entry = ttk.Entry(controls, textvariable=self.baud, width=12)
        self.baud_entry.pack(side='left')
        self.stop_button = ttk.Button(controls, text='Dừng', command=self.stop, state='disabled')
        self.stop_button.pack(side='right')
        self.start_button = ttk.Button(controls, text='Nạp firmware', command=self.start)
        self.start_button.pack(side='right', padx=8)
        self.status = tk.StringVar(value='Sẵn sàng')
        ttk.Label(frame, textvariable=self.status, font=('Segoe UI', 11, 'bold')).pack(anchor='w', pady=8)
        self.progress = ttk.Progressbar(frame, maximum=100)
        self.progress.pack(fill='x', pady=(0, 12))
        ttk.Label(frame, text='Log console').pack(anchor='w')
        self.console = ScrolledText(frame, wrap='word', bg='#101820', fg='#dce6ef', insertbackground='white', font=('Consolas', 10), state='disabled')
        self.console.pack(fill='both', expand=True, pady=(6, 0))
        self.refresh_ports()
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.after(80, self.poll)

    def refresh_ports(self):
        from serial.tools.list_ports import comports
        values = ['Tự động'] + sorted(p.device for p in comports())
        self.ports['values'] = values
        if self.port.get() not in values:
            self.port.set(values[0])

    def select_file(self):
        path = filedialog.askopenfilename(title='Chọn firmware QuecPython', filetypes=[('Firmware', '*.zip *.bin *.pac *.lod *.blf *.mbn *.binpkg'), ('All files', '*.*')])
        if path:
            self.firmware.set(path)

    def log(self, line):
        self.console.configure(state='normal')
        self.console.insert('end', line)
        # Bound console memory during long production sessions.
        if int(self.console.index('end-1c').split('.')[0]) > 12000:
            self.console.delete('1.0', '2000.0')
        self.console.see('end')
        self.console.configure(state='disabled')

    def busy(self, active):
        for widget in (self.path_entry, self.browse, self.refresh, self.baud_entry, self.start_button):
            widget.configure(state='disabled' if active else 'normal')
        self.ports.configure(state='disabled' if active else 'readonly')
        self.stop_button.configure(state='normal' if active else 'disabled')

    def start(self):
        path = self.firmware.get().strip()
        if not Path(path).is_file():
            messagebox.showerror('Firmware', 'Vui lòng chọn file firmware hợp lệ.')
            return
        if not self.baud.get().isdigit() or int(self.baud.get()) <= 0:
            messagebox.showerror('Baudrate', 'Baudrate phải là số nguyên dương.')
            return
        args = ['--no-pause', '-l', '-b', self.baud.get(), '-f', path]
        if self.port.get() != 'Tự động':
            args = ['-d', self.port.get()] + args
        if getattr(sys, 'frozen', False):
            cmd = [sys.executable, '--worker'] + args
        else:
            cmd = [sys.executable, '-u', str(Path(__file__).with_name('QuecPythonDownload.py'))] + args
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        env['PYTHONUNBUFFERED'] = '1'
        try:
            self.process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW, env=env)
        except OSError as exc:
            messagebox.showerror('Không thể nạp', str(exc))
            return
        self.stopping = self.succeeded = self.failed = False
        self.progress['value'] = 0
        self.busy(True)
        self.status.set('Đang nạp firmware...')
        self.log('\n' + '=' * 72 + '\nFirmware: ' + path + '\n')
        threading.Thread(target=self.read_output, args=(self.process,), daemon=True).start()

    def read_output(self, process):
        try:
            for line in iter(process.stdout.readline, b''):
                self.events.put(('log', line.decode('utf-8', errors='replace')))
        finally:
            process.stdout.close()
            self.events.put(('done', process.wait()))

    def stop(self):
        if self.process is None or self.stopping:
            return
        self.stopping = True
        self.status.set('Đang dừng...')
        self.stop_button.configure(state='disabled')
        self.log('Đang dừng tiến trình nạp. Module có thể cần vào lại chế độ download.\n')
        process = self.process
        def terminate():
            if process.poll() is None:
                result = subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                if result.returncode and process.poll() is None:
                    self.events.put(('log', 'Không thể dừng tiến trình: ' + result.stderr.decode(errors='replace') + '\n'))
                    self.events.put(('stop_failed', None))
        threading.Thread(target=terminate, daemon=True).start()

    def poll(self):
        for _ in range(300):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == 'log':
                self.log(value)
                if re.search(r'"status"\s*:\s*"SUCCEEDED"', value) or 'all finished. total time:' in value or 'DownLoad Passed' in value or 'Download successfull' in value:
                    self.succeeded = True
                if 'Traceback (most recent call last)' in value or re.search(r'"status"\s*:\s*"(?:FAILED|FAIL)"', value) or '=======Failed=======' in value:
                    self.failed = True
                match = re.search(r'(?:Progress\s*:\s*|"progress"\s*:\s*)(\d+)', value)
                if match:
                    self.progress['value'] = min(100, int(match[1]))
            elif kind == 'stop_failed':
                self.stopping = self.closing = False
                self.status.set('Không thể dừng; xem log')
                self.stop_button.configure(state='normal')
            elif kind == 'done':
                self.process = None
                self.busy(False)
                if self.stopping:
                    result = 'Đã dừng'
                elif value != 0 or self.failed:
                    result = 'Nạp thất bại — xem log console'
                elif self.succeeded:
                    result = 'Nạp thành công — nhấn Nạp firmware để nạp module tiếp theo'
                    self.progress['value'] = 100
                else:
                    result = 'Đã kết thúc — kiểm tra kết quả trong log'
                self.stopping = False
                self.start_button.focus_set()
                self.status.set(result)
                self.log('\n' + result + '\n')
                if self.closing:
                    self.root.destroy()
                    return
        self.root.after(80, self.poll)

    def close(self):
        if self.process is not None:
            if messagebox.askyesno('Đang nạp firmware', 'Dừng tác vụ nạp và đóng chương trình?'):
                self.closing = True
                self.stop()
        else:
            self.root.destroy()


if __name__ == '__main__':
    if '--worker' in sys.argv:
        sys.argv.remove('--worker')
        from QuecPythonDownload import main
        main()
    else:
        DownloadApp(tk.Tk()).root.mainloop()
