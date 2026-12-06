"""仅从应用内隔离解释器启动；命令均为固定动作，不接受脚本或任意命令。"""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT/'site'), str(ROOT/'vendor/pmca_source')]
import compat  # noqa: E402  平台垫片必须在其余引擎模块之前生效
from common import load, save, sha


def selfcheck():
    from Cryptodome.PublicKey import RSA
    from cryptography.hazmat.primitives import serialization
    import numpy
    import usb
    from pmca.usb.sony import SonySenserAuthDevice
    from a7r5dat import tool
    import ctypes
    ctypes.CDLL(str(ROOT/'lib'/compat.libusb_name()))
    private = RSA.import_key((ROOT/'keys/research-signing-private.pem').read_bytes())
    public = RSA.import_key((ROOT/'keys/research-public.pem').read_bytes())
    if private.public_key().export_key() != public.export_key():raise ValueError('签名密钥不配对')
    from common import render_template
    manifest = load(ROOT/'templates.json')
    for name in manifest['files']:
        render_template(name, '0123456789abcdef0123456789abcdef', manifest['hash_marker'])
    return dict(ok=True, python=sys.version.split()[0], numpy=numpy.__version__, key_pair_verified=True,
                templates_verified=True, authentication_module_imported=True, usb_library_loaded=True, USB_enumerated=False,
                camera_IO=False, qemu_required=False)


def probe():
    """只读自检：枚举设备、读取描述符并比对接口指纹；不启动服务、不写文件。"""
    import host
    info = host.identify()
    if info.get('kind') != 'ordinary':
        return dict(info, interface=None, expected_interface=None, driver_ready=False,
                    next_step='请在相机上选择「海量存储器 / MSC」并保持连接')
    import usb.core
    import usb.util
    import usb.backend.libusb1
    from system_dump.usb_adapter import LIBUSB_PATH
    from system_dump.core import VID
    backend = usb.backend.libusb1.get_backend(find_library=lambda _: str(LIBUSB_PATH))
    if backend is None:
        raise RuntimeError('libusb 后端不可用')
    devices = list(usb.core.find(find_all=True, idVendor=VID, backend=backend))
    if len(devices) != 1:
        raise ValueError('请只连接一台相机')
    device = devices[0]
    expected = dict(number=0, interface_class=8, subclass=6, protocol=80, endpoints=[2, 129])
    try:
        model = usb.util.get_string(device, device.iProduct)
        interface = device.get_active_configuration()[(0, 0)]
        observed = dict(number=int(interface.bInterfaceNumber),
                        interface_class=int(interface.bInterfaceClass),
                        subclass=int(interface.bInterfaceSubClass),
                        protocol=int(interface.bInterfaceProtocol),
                        endpoints=sorted(int(e.bEndpointAddress) for e in interface))
    except Exception as error:
        return dict(info, interface=None, expected_interface=expected, driver_ready=False,
                    driver_error=f'{type(error).__name__}: {error}',
                    next_step='读取设备描述符失败：Windows 需要先为该设备绑定 WinUSB 驱动')
    finally:
        try:
            usb.util.dispose_resources(device)
        except Exception:
            pass
    ready = observed == expected
    return dict(info, model=model, interface=observed, expected_interface=expected,
                driver_ready=ready,
                next_step='驱动与接口指纹均匹配，可以开始安装' if ready else
                '接口指纹与已适配格式不符，停止，不要继续写入')


def execute(action, request, job):
    job = Path(job)
    if action == 'probe':
        return probe()
    if action == 'firmware':
        import firmware
        return firmware.build(request, job)
    if action == 'device':
        import device
        try:
            result = device.run(request, job)
        except Exception as error:
            started = (job/'ATTEMPT_LOCK').exists()
            result = dict(kind=request['kind'], error=str(error), task_complete=False,
                          device_IO=started, can_replug=not started, automatic_retry=False)
        save(job/'result.json', result)
        return result
    if action == 'recovery':
        import host
        from policy import pre_service_failure
        previous = request['previous']
        if previous.get('task_complete') is not True and not pre_service_failure(previous):
            raise ValueError('服务已启动或阶段证据不全，禁止按普通恢复流程重试')
        # 跨次检查重新识别唯一A7R5，不把上次端口、媒体或驱动当作本次基线。
        current = host.snapshot(job, 'current')
        if current.get('kind') != 'ordinary' or current.get('model') != 'ILCE-7RM5' or not current.get('media') or not current.get('drivers'):
            raise ValueError('当前未识别到A7R5的MSC连接，请在相机上选择MSC')
        proof = host.observe(current, lambda label, timeout=5:host.snapshot(job, label, timeout, current['location_id']))
        return dict(previous, USB_recovered=proof['recovered'], recovery_baseline=current, host_recovery=proof)
    raise ValueError('不支持的动作')


# Windows 的默认文本编码是 ANSI 代码页，而引擎按 UTF-8 读写（与 macOS 一致）。
# 真正执行前以 UTF-8 模式重启自身，保证所有 open() 与 stdout 都是 UTF-8。
if __name__ == '__main__':
    if not sys.flags.utf8_mode:
        os.execv(sys.executable,
                 [sys.executable, '-X', 'utf8', str(Path(__file__).resolve())] + sys.argv[1:])
    os.umask(0o077)
    try:
        if sys.argv[1:] == ['probe']:
            result = probe()
        elif sys.argv[1:] == ['selfcheck']:
            result = selfcheck()
        elif len(sys.argv) == 4 and sys.argv[1] in ('firmware', 'device', 'recovery'):
            request = load(sys.argv[2]);result = execute(sys.argv[1], request, sys.argv[3])
        else:raise ValueError('命令格式无效')
        print(json.dumps(dict(result=result), ensure_ascii=False), flush=True)
    except Exception as error:
        print(json.dumps(dict(error=str(error)), ensure_ascii=False), flush=True)
        sys.exit(1)
