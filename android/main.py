"""Secure Bahmni student app (Android). Thin Kivy screen around secure_student.main(): same download, AES-256-GCM
encryption and upload as the desktop/Termux version. The student only types the personal Bahmni user name and password."""
import io, os, sys, threading, traceback
from pathlib import Path


def _globalize_libpython():
    """Android: make libpython's symbols visible to extension modules that are not linked against it
    (the Rust-based cryptography _rust.abi3.so otherwise fails with: cannot locate symbol "PyExc_TypeError")."""
    try:
        import ctypes
        paths = []
        with open('/proc/self/maps') as f:
            for line in f:
                if 'libpython' in line:
                    path = line.split()[-1]
                    if path.endswith('.so') and path not in paths:
                        paths.append(path)
        for path in paths:
            ctypes.CDLL(path, mode=ctypes.RTLD_GLOBAL)
    except Exception:
        pass


_globalize_libpython()


from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput


class LogStream(io.TextIOBase):
    def __init__(self, sink):
        self.sink = sink
    def write(self, s):
        if s:
            self.sink(s)
        return len(s)
    def flush(self):
        pass
    def isatty(self):
        return False


class StudentApp(App):
    title = 'Secure Bahmni Student'

    def build(self):
        Window.allow_screensaver = False          # keep the screen on during the long download
        root = BoxLayout(orientation='vertical', padding=12, spacing=8)
        self.user = TextInput(hint_text='Bahmni user name', multiline=False, size_hint_y=None, height=48,
                              write_tab=False, input_type='text')
        self.pw = TextInput(hint_text='Bahmni password', password=True, multiline=False, size_hint_y=None,
                            height=48, write_tab=False)
        self.btn = Button(text='Download, encrypt and send', size_hint_y=None, height=56)
        self.btn.bind(on_release=self.start)
        self.demo = Button(text='Send dummy test data (no Bahmni)', size_hint_y=None, height=48)
        self.demo.bind(on_release=self.start_demo)
        self.log = Label(text='Enter your personal Bahmni user name and password, then tap the button.\n'
                              'Keep this app open and the screen on until it says Finished.',
                         size_hint_y=None, halign='left', valign='top', markup=False)
        self.log.bind(width=lambda *_: setattr(self.log, 'text_size', (self.log.width, None)),
                      texture_size=lambda *_: setattr(self.log, 'height', self.log.texture_size[1]))
        sv = ScrollView()
        sv.add_widget(self.log)
        self.sv = sv
        for w in (self.user, self.pw, self.btn, self.demo, sv):
            root.add_widget(w)
        return root

    # ---- logging from the worker thread
    def say(self, text):
        Clock.schedule_once(lambda dt: self._append(text))

    def _append(self, text):
        self.log.text = (self.log.text + text)[-12000:]
        self.sv.scroll_y = 0

    def start(self, *_):
        user, pw = self.user.text.strip(), self.pw.text
        if not user or not pw:
            self._append('\nPlease type your Bahmni user name and password.')
            return
        self.btn.disabled = self.demo.disabled = True
        self.log.text = ''
        threading.Thread(target=self.work, args=(user, pw), daemon=True).start()

    def start_demo(self, *_):
        self.btn.disabled = self.demo.disabled = True
        self.log.text = ''
        threading.Thread(target=self.work_demo, daemon=True).start()

    def work_demo(self):
        old = sys.stdout, sys.stderr, sys.stdin
        sys.stdout = sys.stderr = LogStream(self.say)
        sys.stdin = io.StringIO('')
        try:
            data = Path(self.user_data_dir)
            data.mkdir(parents=True, exist_ok=True)
            os.environ.setdefault('HOME', str(data))
            os.environ.setdefault('SBAHMNI_STATE', str(data / 'state'))
            import demo_upload
            demo_upload.run_demo(log=lambda m: print(m + '\n'))
            print('\nDemo finished. Send the receipt above to the administrator.')
        except SystemExit as e:
            print('\n' + (e.code if isinstance(e.code, str) else 'Demo stopped.'))
        except Exception as e:
            print(f'\nSomething went wrong: {type(e).__name__}: {e}')
        finally:
            sys.stdout, sys.stderr, sys.stdin = old
            Clock.schedule_once(lambda dt: setattr(self.btn, 'disabled', False))
            Clock.schedule_once(lambda dt: setattr(self.demo, 'disabled', False))

    def work(self, user, pw):
        old = sys.stdout, sys.stderr, sys.stdin
        sys.stdout = sys.stderr = LogStream(self.say)
        sys.stdin = io.StringIO('')                       # never a terminal: no prompts, nothing blocks
        try:
            data = Path(self.user_data_dir)
            data.mkdir(parents=True, exist_ok=True)
            os.environ.setdefault('HOME', str(data))
            os.environ.setdefault('SBAHMNI_STATE', str(data / 'state'))
            import secure_student as ss
            cfg = ss.load_config()
            if not cfg.get('student_id') or not cfg.get('token') or not cfg.get('bahmni_base'):
                raise SystemExit('This app has no settings (client_config.json). Ask the administrator for the correct app.')
            collector = ss.load_collector()
            collector.USERNAME, collector.PASSWORD = user, pw   # personal credentials, kept only in memory
            def hard_exit(code):
                raise SystemExit(code)                         # never os._exit(): that would close the whole app
            collector.hard_exit = hard_exit
            argv = ['--out', str(data / 'ward_data'), 'fetch', '--base', cfg['bahmni_base'], '--low-memory']
            if cfg.get('verify_tls'):
                argv.append('--verify-tls')
            if cfg.get('ward'):
                argv += ['--ward', cfg['ward'], '--yes']
            ss.main(argv)
            print('\nFinished. You can close the app.')
        except SystemExit as e:
            if isinstance(e.code, str):
                print('\n' + e.code)
            elif e.code:
                print(f'\nStopped (code {e.code}). Open the app and try again; unsent data is kept and re-sent automatically.')
            else:
                print('\nFinished. You can close the app.')
        except Exception as e:
            print(f'\nSomething went wrong: {type(e).__name__}: {e}\nTell the administrator.')
            traceback.print_exc(file=sys.stdout)
        finally:
            sys.stdout, sys.stderr, sys.stdin = old
            Clock.schedule_once(lambda dt: setattr(self.btn, 'disabled', False))
            Clock.schedule_once(lambda dt: setattr(self.demo, 'disabled', False))
            Clock.schedule_once(lambda dt: setattr(self.pw, 'text', ''))


if __name__ == '__main__':
    StudentApp().run()
