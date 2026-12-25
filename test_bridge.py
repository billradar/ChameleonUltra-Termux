import unittest
from unittest.mock import patch
import cu_termux as cu

class Tests(unittest.TestCase):
    @patch("subprocess.check_output")
    def test_paths(self,ls):
        for end in ("002","003"):
            path="/dev/bus/usb/001/"+end
            ls.return_value=cu.json.dumps([path])
            self.assertEqual(cu.choose_device(),path)
        for ls.return_value in ('[]','["a","b"]','["/tmp/x"]'):
            with self.assertRaises(ValueError): cu.choose_device()
        self.assertEqual(cu.choose_device(path),path)

    def test_stream(self):
        from unittest.mock import Mock
        peer,usb=Mock(),Mock()
        frame=bytes.fromhex("11ef03e8000000001500")
        peer.recv.side_effect=[frame[:4],frame[4:]+frame,b""]
        usb.read.side_effect=[b"",b"reply"]
        with patch("select.select",return_value=([peer],[],[])):
            cu.relay(peer,usb)
        self.assertEqual([x.args[0] for x in usb.write.call_args_list],[frame,frame])
        peer.sendall.assert_called_once_with(b"reply")
