# Lisans: GPL-3.0 (LICENSE dosyasına bak)
"""Uçbirim: gerçek kabuk. Her pencere kendi sanal uçbirimini (pty) alır."""
import fcntl
import os
import pwd
import shutil
import signal
import struct
import subprocess
import termios
from pathlib import Path

from PyQt6.QtCore import QSocketNotifier


def kabuk():
    k = os.environ.get("SHELL") or pwd.getpwuid(os.getuid()).pw_shell
    return k if k and shutil.which(k) else "/bin/bash"


class Ucbirim:
    """cikti(bytes) ve bitti(kod) ile haber verir."""

    def __init__(self, komut, kol, sat, ortam, cikti, bitti):
        self.cikti, self.bitti = cikti, bitti
        self.ana, uc = os.openpty()
        self.tampon = b""
        self.boy(kol, sat)
        a = [kabuk()] + (["-ic", komut] if komut else [])
        ortam = {k: v for k, v in ortam.items() if k not in ("COLUMNS", "LINES")}
        try:
            # setsid -c: kabuk bu uçbirimin sahibi olur, Ctrl+C çalışır
            self.s = subprocess.Popen(
                ["env", "--default-signal", "setsid", "-c", "-w", *a], stdin=uc, stdout=uc, stderr=uc, cwd=Path.home(),
                env=ortam | {"TERM": "xterm-256color", "COLORTERM": "truecolor"}, close_fds=True)
        except OSError:
            os.close(self.ana)
            raise
        finally:
            os.close(uc)
        os.set_blocking(self.ana, False)
        self.oku = QSocketNotifier(self.ana, QSocketNotifier.Type.Read)
        self.oku.activated.connect(self.okuyunca)
        self.yaz_b = QSocketNotifier(self.ana, QSocketNotifier.Type.Write)
        self.yaz_b.setEnabled(False)
        self.yaz_b.activated.connect(self.bosalt)

    def okuyunca(self, *_):
        try:
            v = os.read(self.ana, 65536)
        except BlockingIOError:
            return
        except OSError:
            v = b""
        if v:
            self.cikti(v)
        else:
            self.birak()
            try:
                kod = self.s.wait(2)
            except subprocess.TimeoutExpired:
                kod = 0
            self.bitti(kod)

    def yaz(self, v):
        self.tampon += v
        self.bosalt()

    def bosalt(self, *_):
        if self.ana < 0:
            return
        try:
            while self.tampon:
                n = os.write(self.ana, self.tampon[:4096])
                self.tampon = self.tampon[n:]
        except BlockingIOError:
            pass
        except OSError:
            self.tampon = b""
        self.yaz_b.setEnabled(bool(self.tampon))

    def boy(self, kol, sat):
        if self.ana >= 0:
            fcntl.ioctl(self.ana, termios.TIOCSWINSZ,
                        struct.pack("HHHH", max(2, min(1000, sat)), max(2, min(1000, kol)), 0, 0))

    def birak(self):
        if self.ana >= 0:
            self.oku.setEnabled(False)
            self.yaz_b.setEnabled(False)
            os.close(self.ana)  # kabuk SIGHUP alır
            self.ana = -1

    def kapat(self):
        self.birak()
        if self.s.poll() is None:
            self.s.send_signal(signal.SIGHUP)
            try:
                self.s.wait(0.3)
            except subprocess.TimeoutExpired:
                self.s.terminate()
