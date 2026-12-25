# ChameleonUltra-Termux

为已有的 Chameleon Ultra 官方 Python CLI 提供免 Root USB 通信。使用 Termux:API 和 libusb，保留官方源码。仅支持已测试布局的 6868:8686 设备。默认通过私有 Unix 套接字传递一次 USB FD，随后由 CLI 进程直接读写 libusb，设置并回读 115200 8N1，关闭时恢复原参数。运行 CU_BACKEND=bridge cu-termux 可回退到已验证的转发模式，不监听 TCP 端口。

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

每次连接重新枚举。只有一个 USB 设备时自动选择，获得授权后核对 VID/PID。多个设备时运行 termux-usb -l，再按实际地址运行 cu-termux /dev/bus/usb/001/002。显式指定的地址在重插后可能失效。仅桥接模式下，自动连接语法不兼容时可尝试 hw connect -p tcp:127.0.0.1:4321，此地址只作内部标识。

## 验证范围

前版在 Android Termux、Python 3.14 和 libusb 1.0.30 上实测固件 v2.3 查询与断开恢复。桥接模式已通过两轮自动发现及重连。Python 直连仍需真机验证，连接时应显示 USB direct 115200 8N1，断开时应显示 LINE_CODING_RESTORE=PASS。运行 python -m unittest -v 做离线测试。未验证热拔插、DFU 或长时间运行。退出前建议执行 hw disconnect，正常恢复时显示 Kernel driver states: 1 1。

卸载快捷命令前用 readlink "$PREFIX/bin/cu-termux" 确认指向本项目，再执行 unlink "$PREFIX/bin/cu-termux"。

## 安装与卸载

已有官方 CLI 和虚拟环境时，在项目根目录运行 `bash install.sh`。脚本检查环境，创建或复用指向本项目的 cu-termux 快捷命令。卸载时运行 `bash install.sh remove`，只移除指向此项目的链接，保留设备数据和虚拟环境。

也可以运行 `bash build-deb.sh` 生成架构无关的 Termux 启动器包。请先卸载源码快捷命令，再运行 `apt install ./cu-termux_0.2.0_all.deb`。包依赖系统 Python、libusb、bash、termux-api 和 coreutils，仍需另装配套 Android 应用以及官方 CLI 和虚拟环境。包管理器卸载命令为 `apt remove cu-termux`。仅支持标准 com.termux 前缀。

意外拔出时无法向离线设备恢复参数。重新插入后运行 hw connect，如此前指定了固定路径请重新启动并重新选择。仅模拟了断开异常，尚未做真机热拔插验收。
