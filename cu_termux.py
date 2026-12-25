"""Termux Chameleon Ultra, tested device layout 6868:8686. No TCP listener."""
import json, re, os, sys, socket, select, subprocess, tempfile, time, runpy, shlex
from pathlib import Path
from types import SimpleNamespace
import ctypes as c
from contextlib import ExitStack

P, I, ref = c.c_void_p, c.c_int, c.byref

def check(rc, name):
    if rc < 0:
        raise OSError(f"{name}: libusb {rc}")
    return rc

class USB:
    def __init__(self, stack, fd):
        u = self.u = c.CDLL("libusb-1.0.so")
        ctx, h = P(), P()
        self.h = h
        u.libusb_get_device.restype = P
        check(u.libusb_set_option(P(), I(2)), "NO_DEVICE_DISCOVERY")
        check(u.libusb_init(ref(ctx)), "init")
        stack.callback(u.libusb_exit, ctx)
        check(u.libusb_wrap_sys_device(ctx,c.c_ssize_t(fd),ref(h)), "wrap")
        stack.callback(u.libusb_close,h)
        desc = c.create_string_buffer(18)
        check(u.libusb_get_device_descriptor(P(u.libusb_get_device(h)),desc),"descriptor")
        if desc.raw[8:12] != bytes.fromhex("68688686"):
            raise ValueError("Expected USB 6868:8686")
        check(u.libusb_set_auto_detach_kernel_driver(h,1),"auto detach")
        stack.callback(self.report)
        for i in (0,1):
            check(u.libusb_claim_interface(h,i),f"claim {i}")
            stack.callback(self.release,i)
        self.lines(3)
        stack.callback(self.lines,0)
        time.sleep(.3)

    def lines(self,state):
        check(self.u.libusb_control_transfer(self.h,0x21,0x22,state,0,P(),0,1500),"DTR/RTS")

    def release(self,i):
        check(self.u.libusb_release_interface(self.h,i),f"release {i}")

    def report(self):
        print("Kernel driver states:",*[self.u.libusb_kernel_driver_active(self.h,i) for i in (0,1)],flush=True)

    def transfer(self,ep,buf,n,ms):
        count=I()
        rc=self.u.libusb_bulk_transfer(self.h,ep,buf,n,ref(count),ms)
        if ep==0x81 and rc==-7:
            return count.value
        check(rc,f"endpoint {ep:#x}")
        return count.value

    def read(self):
        buf=c.create_string_buffer(64)
        return c.string_at(buf,self.transfer(0x81,buf,64,25))

    def write(self,data):
        if self.transfer(1,c.create_string_buffer(data),len(data),2000)!=len(data):
            raise OSError("short USB write")

def relay(conn,usb):
    pending=bytearray()
    conn.settimeout(3)
    while True:
        if select.select([conn],[],[],0)[0]:
            data=conn.recv(4096)
            if not data: return
            pending.extend(data)
            while len(pending)>=9:
                if pending[:2]!=b'\x11\xef' or sum(pending[:9])%256:
                    raise ValueError("Invalid frame header")
                n=10+int.from_bytes(pending[6:8],"big")
                if len(pending)<n: break
                if sum(pending[:n])%256: raise ValueError("Invalid frame checksum")
                usb.write(bytes(pending[:n]))
                del pending[:n]
        data=usb.read()
        if data: conn.sendall(data)

def helper(path):
    import signal
    def stop(*_): raise SystemExit(1)
    signal.signal(signal.SIGTERM,stop)
    with socket.socket(socket.AF_UNIX) as conn:
        conn.connect(path)
        with ExitStack() as stack:
            usb=USB(stack,int(os.environ["TERMUX_USB_FD"]))
            conn.sendall(b'R')
            relay(conn,usb)

class Local(socket.socket):
    def __init__(self,*args,**kw):
        super().__init__(socket.AF_UNIX)
        self.proc=None
        self.tmp=None

    def connect(self,addr):
        if addr!=("127.0.0.1",4321):
            raise OSError("USB launcher only supports 127.0.0.1:4321")
        device=choose_device(os.environ.get("CU_DEVICE"))
        self.tmp=tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        base=Path(self.tmp.name)
        path=str(base/"s")
        script=base/"run"
        script.write_text("#!/data/data/com.termux/files/usr/bin/sh\nexec "+
            shlex.join([sys.executable,str(Path(__file__).resolve()),"--helper",path])+"\n")
        script.chmod(0o700)
        try:
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind(path)
                listener.listen(1)
                listener.settimeout(.25)
                self.proc=subprocess.Popen(["termux-usb","-r","-E","-e",str(script),device])
                end=time.monotonic()+45
                while True:
                    try:
                        peer,_=listener.accept()
                        break
                    except TimeoutError:
                        if self.proc.poll() is not None or time.monotonic()>end:
                            raise OSError("USB helper unavailable, check permission and VID/PID")
                with peer:
                    peer.settimeout(6)
                    if peer.recv(1)!=b'R': raise OSError("USB initialization failed")
                    os.dup2(peer.fileno(),self.fileno(),inheritable=False)
                    self.setblocking(True)
        except BaseException:
            self.close()
            raise

    def recv(self,*args):
        data=super().recv(*args)
        if not data:
            self.close()
            raise ConnectionResetError("USB disconnected")
        return data

    def shutdown(self,how=socket.SHUT_RDWR):
        try: super().shutdown(how)
        except OSError: pass
        self.close()

    def close(self):
        super().close()
        if self.proc:
            p,self.proc=self.proc,None
            try: p.wait(timeout=6)
            except subprocess.TimeoutExpired:
                print("USB helper still running; check device before reconnecting")
        if self.tmp:
            self.tmp.cleanup()
            self.tmp=None

class Backend:
    def __init__(self): self.current=None
    def __getattr__(self,k): return getattr(socket,k)
    def socket(self,*args,**kwargs):
        if self.current is not None: self.current.close()
        self.current=Local()
        return self.current

def choose_device(explicit=None):
    if explicit:
        path=explicit
    else:
        paths=json.loads(subprocess.check_output(["termux-usb","-l"],text=True,timeout=12))
        if not isinstance(paths,list) or len(paths)!=1:
            raise ValueError("Connect one USB device or specify /dev/bus/usb/BBB/DDD")
        path=paths[0]
    if not isinstance(path,str) or not re.fullmatch(r"/dev/bus/usb/[0-9]{3}/[0-9]{3}",path):
        raise ValueError("Invalid USB device path")
    return path

def main():
    import cu_direct
    root=Path(os.environ.get("CU_SCRIPT_DIR",str(Path.home()/"ChameleonUltra/software/script"))).resolve()
    if not (root/"chameleon_cli_main.py").is_file():
        raise SystemExit("Set CU_SCRIPT_DIR to the official software/script directory")
    os.chdir(root)
    sys.path.insert(0,str(root))
    if len(sys.argv)>1 and sys.argv[1].startswith("/dev/bus/usb/"):
        os.environ["CU_DEVICE"]=choose_device(sys.argv.pop(1))
    import serial.tools.list_ports_linux as ports
    ports.comports=lambda *a,**kw: [SimpleNamespace(vid=0x6868,pid=0x8686,device="tcp:127.0.0.1:4321")]
    sys.modules["serial.tools.list_ports_posix"]=ports
    import chameleon_com as com
    if os.getenv("CU_BACKEND","direct")=="bridge":
        backend=Backend()
        com.socket=backend
    else:
        backend=cu_direct.Factory()
        ports.comports=lambda *a,**kw: [SimpleNamespace(vid=0x6868,pid=0x8686,device="cu-usb")]
        # Select upstream serial branch for this module only.
        com.ANDROID=False
        com.serial=backend
    print("Termux USB: hw connect")
    try: runpy.run_path("chameleon_cli_main.py",run_name="__main__")
    finally:
        if backend.current is not None: backend.current.shutdown()

if __name__=="__main__":
    if sys.argv[1:2]==["--helper"]: helper(sys.argv[2])
    else: main()
