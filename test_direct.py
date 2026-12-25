import unittest, os, socket
from unittest.mock import patch, Mock
import cu_direct as d

class Tests(unittest.TestCase):
    def test_fd(self):
        a,b=socket.socketpair()
        with a,b,open('/dev/null','rb') as f:
            socket.send_fds(a,[b'U'],[f.fileno()])
            data,fds,_,_=socket.recv_fds(b,1,1)
            with os.fdopen(fds[0],'rb') as dup:
                self.assertEqual(data,b'U')
                self.assertEqual(os.fstat(dup.fileno()),os.fstat(f.fileno()))

    def test_config(self):
        usb=d.CDC.__new__(d.CDC)
        usb.h=None
        usb.u=Mock()
        state=[bytes(7)]
        def control(h,typ,req,x,y,buf,n,t):
            if req==0x20: state[0]=buf.raw
            else: buf.raw=state[0]
            return 7
        usb.u.libusb_control_transfer.side_effect=control
        usb.configure(d.TARGET)
        self.assertEqual(int.from_bytes(state[0][:4],"little"),115200)
        usb.restore(bytes(7))
        self.assertEqual(state[0],bytes(7))

    @patch('cu_direct.get_fd',side_effect=lambda:os.open('/dev/null',os.O_RDONLY))
    @patch('cu_direct.CDC')
    def test_lifecycle(self,cdc,fd):
        usb=cdc.return_value
        usb.coding.return_value=b'initial'
        for i in range(2):
            port=d.Direct('cu-usb',115200)
            usb.read.return_value=b'abc'
            self.assertEqual(port.read(),b'a')
            self.assertEqual(port.read(2),b'bc')
            self.assertEqual(port.write(b'123'),3)
            port.close()
            port.close()
        usb.configure.side_effect=OSError
        with self.assertRaises(OSError): d.Direct('cu-usb',115200)
        self.assertEqual(usb.restore.call_count,3)
        usb.restore.assert_called_with(b'initial')

    def test_unplug_cleanup(self):
        port=d.Direct.__new__(d.Direct)
        port.lock=d.threading.Lock()
        port.is_open=True
        port.stack=d.ExitStack()
        release=Mock()
        port.stack.callback(release)
        port.stack.callback(Mock(side_effect=OSError("device removed")))
        with patch("sys.stderr") as stderr:
            port.close()
            port.close()
            self.assertTrue(stderr.write.called)
        release.assert_called_once()
        self.assertFalse(port.is_open)
