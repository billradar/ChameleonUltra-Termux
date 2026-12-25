"""Single FD handoff. All device traffic stays in the CLI process."""
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import shlex
import ctypes as c
from pathlib import Path
from contextlib import ExitStack
from cu_termux import USB, choose_device, check

TARGET = bytes.fromhex("00 c2 01 00 00 00 08")

def get_fd():
    device = choose_device(os.getenv("CU_DEVICE"))
    with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as server:
        address = str(Path(tmp)/"usb")
        server.bind(address)
        server.listen(1)
        server.settimeout(.25)
        script = Path(tmp)/"passfd"
        cmd = shlex.join([sys.executable, str(Path(__file__).resolve()), address])
        script.write_text("#!/data/data/com.termux/files/usr/bin/sh\nexec " + cmd + "\n")
        script.chmod(0o700)
        with subprocess.Popen(["termux-usb","-r","-E","-e",str(script),device]) as p:
            try:
                deadline = time.monotonic()+45
                while True:
                    try:
                        peer,_ = server.accept()
                        break
                    except TimeoutError:
                        if p.poll() is not None or time.monotonic()>deadline:
                            raise OSError("USB permission or helper failed")
                with peer:
                    peer.settimeout(4)
                    data,fds,flags,_ = socket.recv_fds(peer,1,1,getattr(socket,"MSG_CMSG_CLOEXEC",0))
                    if data != b'U' or len(fds)!=1 or flags & socket.MSG_CTRUNC:
                        for fd in fds: os.close(fd)
                        raise OSError("USB FD handoff failed")
                    os.set_inheritable(fds[0],False)
                    return fds[0]
            finally:
                try: p.wait(timeout=2)
                except subprocess.TimeoutExpired: p.kill()

class CDC(USB):
    def coding(self, value=None):
        buf = c.create_string_buffer(value or bytes(7),7)
        req = (0xa1,0x21) if value is None else (0x21,0x20)
        n = self.u.libusb_control_transfer(self.h,*req,0,0,buf,7,2000)
        if check(n,"line coding") != 7:
            raise OSError("Short CDC control transfer")
        return buf.raw

    def configure(self, value):
        self.coding(value)
        if self.coding()!=value:
            raise OSError("CDC settings readback mismatch")

    def restore(self, value):
        self.configure(value)
        print("LINE_CODING_RESTORE=PASS")

class Direct:
    def __init__(self,port,baudrate):
        if port!="cu-usb" or baudrate!=115200:
            raise ValueError("Use hw connect without -p")
        self.lock=threading.Lock()
        self.timeout=.1
        self.buf=bytearray()
        with ExitStack() as stack:
            fd=get_fd()
            stack.callback(os.close,fd)
            self.usb=CDC(stack,fd)
            stack.callback(self.usb.restore,self.usb.coding())
            self.usb.configure(TARGET)
            print("USB direct 115200 8N1")
            self.stack=stack.pop_all()
            self.is_open=True

    @property
    def dtr(self): return self.is_open

    @dtr.setter
    def dtr(self,value):
        if not value: raise ValueError("DTR required")

    def read(self,size=1):
        deadline=time.monotonic()+self.timeout
        while True:
            with self.lock:
                if not self.is_open: raise OSError("USB closed")
                if not self.buf: self.buf.extend(self.usb.read())
                if self.buf or time.monotonic()>=deadline:
                    result=bytes(self.buf[:size])
                    del self.buf[:size]
                    return result
            time.sleep(.001)

    def write(self,data):
        with self.lock:
            if not self.is_open: raise OSError("USB closed")
            self.usb.write(bytes(data))
            return len(data)

    def close(self):
        with self.lock:
            if self.is_open:
                self.is_open=False
                try:
                    self.stack.close()
                except OSError as error:
                    print(f"USB cleanup incomplete: {error}",file=sys.stderr)

    shutdown=close

class Factory:
    current=None
    def Serial(self,port,baudrate):
        if self.current: self.current.close()
        self.current=Direct(port,baudrate)
        return self.current

if __name__=="__main__":
    with socket.socket(socket.AF_UNIX) as peer:
        peer.connect(sys.argv[1])
        socket.send_fds(peer,[b'U'],[int(os.environ["TERMUX_USB_FD"])])
