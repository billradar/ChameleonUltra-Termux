# ChameleonUltra-Termux

为已有的 Chameleon Ultra 官方 Python CLI 提供免 Root USB 通信。使用 Termux:API 和 libusb，保留官方源码。仅支持已测试布局的 6868:8686 设备。通过私有 Unix 套接字复用官方 Socket 后端，不监听 TCP 端口。

## 已安装官方 CLI 的用户

需要 Termux:API 配套应用、termux-api、libusb、git 和已装好依赖的官方 CLI 虚拟环境。默认目录为 ~/ChameleonUltra/software/script，可通过 CU_SCRIPT_DIR 指定绝对路径。请先断开其他客户端。

```bash
cd ~
git clone https://github.com/billradar/ChameleonUltra-Termux.git
cd ChameleonUltra-Termux
chmod +x chameleon
ln -s "$PWD/chameleon" "$PREFIX/bin/cu-termux"
cu-termux
```

使用独立命令保护已有 chameleon 脚本。进入 CLI 后依次执行以下命令。首次连接请在 Android 授权。

```text
hw connect
hw version
hw disconnect
hw connect
hw version
hw disconnect
```

每次连接重新枚举。只有一个 USB 设备时自动选择，获得授权后核对 VID/PID。多个设备时运行 termux-usb -l，再按实际地址运行 cu-termux /dev/bus/usb/001/002。显式指定的地址在重插后可能失效。自动连接语法不兼容时可尝试 hw connect -p tcp:127.0.0.1:4321，此地址只作内部标识。

## 验证范围

前版在 Android Termux、Python 3.14 和 libusb 1.0.30 上实测固件 v2.3 查询与断开恢复。新版自动发现和重连仍需真机验证。运行 python -m unittest -v 做离线测试。未验证热拔插、DFU 或长时间运行。退出前建议执行 hw disconnect，正常恢复时显示 Kernel driver states: 1 1。

卸载快捷命令前用 readlink "$PREFIX/bin/cu-termux" 确认指向本项目，再执行 unlink "$PREFIX/bin/cu-termux"。
