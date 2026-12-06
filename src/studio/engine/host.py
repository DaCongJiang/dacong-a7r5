"""Windows 主机元数据观察；只在显式动作后枚举，不打开或声明设备。

替代 macOS 的 ioreg/diskutil 组合：
  - 设备身份与物理端口来自 libusb 的设备列表（只枚举，不 open）；
  - 驱动服务名、产品名与媒体容量来自 SetupAPI（只见已绑定驱动，故 WinUSB 下无媒体）。
location_id 与 libusb 的 (bus, port_numbers) 同构编码，跨重枚举可直接比对。
"""
import json
import time
from collections import Counter

from system_dump import winhost
from system_dump.core import MODEL, NORMAL_PID, VID

KINDS = {NORMAL_PID: "ordinary", 0x0336: "service", 0x096F: "transition"}


def physical_port(location):
    """把 location_id 还原成 (bus, 端口链)，与 macOS 版格式一致。"""
    if type(location) is not int or not 0 < location <= 0xFFFFFFFF:
        raise ValueError("USB位置未知")
    ports = []
    ended = False
    for shift in (20, 16, 12, 8, 4):
        value = (location >> shift) & 15
        if value == 0:
            ended = True
        elif ended:
            raise ValueError("USB端口拓扑不连续")
        else:
            ports.append(value)
    if not ports or location & 15:
        raise ValueError("USB端口不能绑定到已知拓扑")
    return location >> 24, ports


def _libusb_devices():
    import usb.core
    import usb.backend.libusb1
    from system_dump.usb_adapter import LIBUSB_PATH

    backend = usb.backend.libusb1.get_backend(find_library=lambda _: str(LIBUSB_PATH))
    if backend is None:
        raise RuntimeError("libusb 后端不可用")
    return list(usb.core.find(find_all=True, idVendor=VID, backend=backend))


def _product_name(dev):
    import usb.util
    try:
        return usb.util.get_string(dev, dev.iProduct)
    except Exception:
        return None


def identify():
    """当前 Sony 设备的身份与主机视图；不连接、不声明接口。"""
    devices = _libusb_devices()
    if not devices:
        return dict(kind="absent", present=False)
    if len(devices) != 1:
        raise ValueError("请只连接一台Sony相机")
    dev = devices[0]
    pid = int(dev.idProduct)
    ports = [int(p) for p in (dev.port_numbers or ())]
    bus = int(dev.bus)
    location = winhost.location_from_points(bus, ports)
    nodes = winhost.sony_nodes()
    node = next((row for row in nodes if row["pid"] == pid), None)
    if node is None and len(nodes) == 1:
        node = nodes[0]
    instance = (node or {}).get("instance") or ""
    product = (node or {}).get("desc") or (node or {}).get("friendly") or _product_name(dev)
    result = dict(
        kind=KINDS.get(pid, "unknown"),
        present=True,
        pid=pid,
        location_id=location,
        bus=bus,
        ports=ports,
        observed_product=product,
        instance=instance,
        drivers=winhost.driver_services(instance) if instance else [],
        media=winhost.media_for(instance) if instance else [],
        model=None,
    )
    if pid not in KINDS:
        raise ValueError("当前USB模式未适配，请在相机上选择MSC")
    if pid != NORMAL_PID:
        return result
    if (product or "").strip() != MODEL:
        raise ValueError(f"仅支持A7R5（ILCE-7RM5），当前报告为：{product!r}")
    result["model"] = MODEL
    return result


def snapshot(out, label, timeout=5, location=None):
    record = identify()
    (out / (label + ".json")).write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    if record.get("kind") == "absent":
        return record
    if location is not None and record["location_id"] != location:
        raise ValueError("本次检查期间USB位置变化，请重新发起检查")
    return record


def observe(baseline, take, seconds=45, interval=2, *, clock=time.monotonic, sleep=time.sleep):
    media = Counter(tuple(row) for row in baseline["media"])
    drivers = set(baseline["drivers"])
    if not drivers:
        raise ValueError("缺少当前驱动基线")
    begin = clock()
    stable = 0
    proof = dict(recovered=False, observations=[], camera_protocol_requests=0)
    for number in range(32):
        left = seconds - (clock() - begin)
        if left <= 0:
            break
        value = take("host-" + str(number), timeout=min(5, left))
        if value.get("location_id") not in (None, baseline["location_id"]):
            raise ValueError("恢复位置不符")
        if value["kind"] == "ordinary":
            now_media = Counter(tuple(row) for row in value["media"])
            now_drivers = set(value["drivers"])
            if now_media - media or now_drivers - drivers:
                raise ValueError("出现基线之外的媒体或驱动")
            stable = stable + 1 if now_media == media and now_drivers == drivers else 0
        else:
            stable = 0
        proof["observations"].append(value)
        if stable >= 2:
            return dict(proof, recovered=True)
        sleep(min(interval, max(0, seconds - (clock() - begin))))
    return proof
