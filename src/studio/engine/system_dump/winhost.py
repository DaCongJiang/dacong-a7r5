"""Windows 主机侧设备观察：SetupAPI / CfgMgr32 取代 macOS 的 ioreg 与 diskutil。

只做只读枚举，不打开、不声明、不重置任何设备。location_id 与 libusb 的
(bus, port_numbers) 使用同一套编码，便于在重枚举后核对是否仍是同一物理端口。
"""
import ctypes
import ctypes.wintypes as wt

from .core import MODEL, NORMAL_PID, VID

setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
cfgmgr32 = ctypes.WinDLL("cfgmgr32")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
ole32 = ctypes.WinDLL("ole32")

DIGCF_PRESENT = 0x2
DIGCF_ALLCLASSES = 0x4
DIGCF_DEVICEINTERFACE = 0x10
SPDRP_DEVICEDESC = 0x0
SPDRP_HARDWAREID = 0x1
SPDRP_SERVICE = 0x4
SPDRP_CLASS = 0x7
SPDRP_FRIENDLYNAME = 0xC
SPDRP_LOCATION_INFORMATION = 0xD
SPDRP_LOCATION_PATHS = 0x23
ERROR_INSUFFICIENT_BUFFER = 122
GUID_DEVINTERFACE_DISK = "{53f56307-b6bf-11d0-94f2-00a0c91efb8b}"


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("ClassGuid", GUID), ("DevInst", wt.DWORD),
                ("Reserved", ctypes.c_void_p)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wt.DWORD),
                ("Reserved", ctypes.c_void_p)]


class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
    # 变长结构：cbSize 必须按 ABI 对齐值填写（x64 为 8），不能取整个缓冲区大小。
    _fields_ = [("cbSize", wt.DWORD), ("DevicePath", ctypes.c_wchar * 1)]


DETAIL_CBSIZE = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6


setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
setupapi.SetupDiEnumDeviceInfo.argtypes = [ctypes.c_void_p, wt.DWORD, ctypes.POINTER(SP_DEVINFO_DATA)]
setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA), wt.DWORD, ctypes.POINTER(wt.DWORD),
    ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD)]
setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA), wt.LPWSTR, wt.DWORD, ctypes.POINTER(wt.DWORD)]
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA), ctypes.POINTER(GUID), wt.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W), wt.DWORD,
    ctypes.POINTER(wt.DWORD), ctypes.POINTER(SP_DEVINFO_DATA)]

cfgmgr32.CM_Get_Parent.argtypes = [ctypes.POINTER(wt.DWORD), wt.DWORD, wt.ULONG]
cfgmgr32.CM_Get_Device_IDW.argtypes = [wt.DWORD, wt.LPWSTR, wt.ULONG, wt.ULONG]
cfgmgr32.CM_Get_Device_ID_Size.argtypes = [ctypes.POINTER(wt.ULONG), wt.DWORD, wt.ULONG]

kernel32.CreateFileW.restype = ctypes.c_void_p
kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
                                 wt.DWORD, wt.DWORD, ctypes.c_void_p]
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
kernel32.DeviceIoControl.argtypes = [ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD,
                                     ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
                                     ctypes.c_void_p]
ole32.CLSIDFromString.argtypes = [wt.LPCWSTR, ctypes.POINTER(GUID)]


def _registry_property(handle, info, prop):
    needed = wt.DWORD(0)
    setupapi.SetupDiGetDeviceRegistryPropertyW(handle, ctypes.byref(info), prop, None,
                                               None, 0, ctypes.byref(needed))
    if needed.value == 0:
        return None
    buf = ctypes.create_string_buffer(needed.value)
    if not setupapi.SetupDiGetDeviceRegistryPropertyW(handle, ctypes.byref(info), prop, None,
                                                      buf, needed.value, ctypes.byref(needed)):
        return None
    raw = bytes(buf[:needed.value])
    if prop == SPDRP_HARDWAREID:
        return [part for part in raw.decode("utf-16-le", "replace").split("\x00") if part]
    return raw.decode("utf-16-le", "replace").rstrip("\x00")


def _instance_id(handle, info):
    needed = wt.DWORD(0)
    setupapi.SetupDiGetDeviceInstanceIdW(handle, ctypes.byref(info), None, 0, ctypes.byref(needed))
    if not needed.value:
        return ""
    buf = ctypes.create_unicode_buffer(needed.value)
    if not setupapi.SetupDiGetDeviceInstanceIdW(handle, ctypes.byref(info), buf, needed.value,
                                                ctypes.byref(needed)):
        return ""
    return buf.value


def _all_devices():
    """枚举当前所有已连接设备节点（含 USB 与其功能子节点）。"""
    handle = setupapi.SetupDiGetClassDevsW(None, None, None, DIGCF_PRESENT | DIGCF_ALLCLASSES)
    if not handle or handle == ctypes.c_void_p(-1).value:
        return
    try:
        index = 0
        while True:
            info = SP_DEVINFO_DATA()
            info.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
            if not setupapi.SetupDiEnumDeviceInfo(handle, index, ctypes.byref(info)):
                return
            index += 1
            yield handle, info
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(handle)


def _parent_id(devinst):
    parent = wt.DWORD(0)
    if cfgmgr32.CM_Get_Parent(ctypes.byref(parent), devinst, 0) != 0:
        return ""
    size = wt.ULONG(0)
    if cfgmgr32.CM_Get_Device_ID_Size(ctypes.byref(size), parent.value, 0) != 0:
        return ""
    buf = ctypes.create_unicode_buffer(size.value + 2)
    if cfgmgr32.CM_Get_Device_IDW(parent.value, buf, size.value + 1, 0) != 0:
        return ""
    return buf.value


def _ancestry(devinst, limit=8):
    chain = []
    current = devinst
    for _ in range(limit):
        parent = wt.DWORD(0)
        if cfgmgr32.CM_Get_Parent(ctypes.byref(parent), current, 0) != 0:
            break
        size = wt.ULONG(0)
        if cfgmgr32.CM_Get_Device_ID_Size(ctypes.byref(size), parent.value, 0) != 0:
            break
        buf = ctypes.create_unicode_buffer(size.value + 2)
        if cfgmgr32.CM_Get_Device_IDW(parent.value, buf, size.value + 1, 0) != 0:
            break
        chain.append(buf.value.lower())
        current = parent.value
    return chain


def sony_nodes():
    """当前已连接的 Sony(0x054c) USB 设备节点。"""
    found = []
    for handle, info in _all_devices():
        ids = _registry_property(handle, info, SPDRP_HARDWAREID) or []
        for item in ids:
            text = item.upper()
            if text.startswith(f"USB\\VID_{VID:04X}&PID_"):
                found.append(dict(
                    instance=_instance_id(handle, info),
                    hardware_id=item,
                    pid=int(text.split("&PID_")[1][:4], 16),
                    desc=_registry_property(handle, info, SPDRP_DEVICEDESC),
                    friendly=_registry_property(handle, info, SPDRP_FRIENDLYNAME),
                    service=_registry_property(handle, info, SPDRP_SERVICE),
                    cls=_registry_property(handle, info, SPDRP_CLASS),
                    location_info=_registry_property(handle, info, SPDRP_LOCATION_INFORMATION),
                    location_paths=_registry_property(handle, info, SPDRP_LOCATION_PATHS),
                ))
                break
    return found


def descendants(instance):
    """挂在给定设备实例下的所有子节点（用于媒体与驱动基线）。"""
    instance = (instance or "").lower()
    if not instance:
        return []
    result = []
    for handle, info in _all_devices():
        candidate = _instance_id(handle, info).lower()
        if not candidate or candidate == instance:
            continue
        if instance in _ancestry(info.DevInst):
            result.append(dict(
                instance=candidate,
                cls=_registry_property(handle, info, SPDRP_CLASS),
                service=_registry_property(handle, info, SPDRP_SERVICE),
                desc=_registry_property(handle, info, SPDRP_DEVICEDESC),
            ))
    return result


def _length(path):
    """磁盘容量；IOCTL_DISK_GET_LENGTH_INFO 不需要读写权限，先试零权限打开。"""
    SHARE = 0x3
    OPEN_EXISTING = 3
    IOCTL_DISK_GET_LENGTH_INFO = 0x0007405C
    for access in (0, 0x80000000):
        handle = kernel32.CreateFileW(path, access, SHARE, None, OPEN_EXISTING, 0, None)
        if not handle or handle == ctypes.c_void_p(-1).value:
            continue
        try:
            value = ctypes.c_longlong(0)
            returned = wt.DWORD(0)
            ok = kernel32.DeviceIoControl(handle, IOCTL_DISK_GET_LENGTH_INFO, None, 0,
                                          ctypes.byref(value), ctypes.sizeof(value),
                                          ctypes.byref(returned), None)
            if ok and value.value > 0:
                return int(value.value)
        finally:
            kernel32.CloseHandle(handle)
    return 0


def disk_interfaces():
    """磁盘接口路径及其所属设备实例。"""
    cls_guid = GUID()
    if ole32.CLSIDFromString(GUID_DEVINTERFACE_DISK, ctypes.byref(cls_guid)) != 0:
        return []
    handle = setupapi.SetupDiGetClassDevsW(ctypes.byref(cls_guid), None, None,
                                           DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if not handle or handle == ctypes.c_void_p(-1).value:
        return []
    found = []
    try:
        index = 0
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not setupapi.SetupDiEnumDeviceInterfaces(handle, None, ctypes.byref(cls_guid),
                                                        index, ctypes.byref(iface)):
                return found
            index += 1
            needed = wt.DWORD(0)
            setupapi.SetupDiGetDeviceInterfaceDetailW(handle, ctypes.byref(iface), None, 0,
                                                      ctypes.byref(needed), None)
            if needed.value < DETAIL_CBSIZE:
                continue
            buf = ctypes.create_string_buffer(needed.value)
            ctypes.memmove(buf, ctypes.byref(wt.DWORD(DETAIL_CBSIZE)), ctypes.sizeof(wt.DWORD))
            info = SP_DEVINFO_DATA()
            info.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                    handle, ctypes.byref(iface),
                    ctypes.cast(buf, ctypes.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W)),
                    needed.value, None, ctypes.byref(info)):
                continue
            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            found.append(dict(path=path, instance=_instance_id(handle, info),
                              ancestry=_ancestry(info.DevInst), bytes=_length(path)))
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(handle)


def media_for(instance):
    """属于该相机节点的整盘媒体：[is_whole, bytes]。"""
    instance = (instance or "").lower()
    rows = []
    if not instance:
        return rows
    for disk in disk_interfaces():
        if instance in disk["ancestry"] and disk["bytes"] > 0:
            rows.append([True, disk["bytes"]])
    rows.sort()
    return rows


def driver_services(instance):
    """该相机节点及其子节点上绑定的驱动服务名（去重排序）。"""
    instance = (instance or "").lower()
    names = set()
    for row in descendants(instance):
        if row["service"]:
            names.add(row["service"])
    for handle, info in _all_devices():
        if _instance_id(handle, info).lower() == instance:
            service = _registry_property(handle, info, SPDRP_SERVICE)
            if service:
                names.add(service)
    return sorted(names)


def location_from_points(bus, ports):
    """与 macOS 的 locationID 同构：bus 占最高字节，端口链自 bit20 起每级 4 位。"""
    if type(bus) is not int or type(ports) not in (list, tuple) or not 1 <= len(ports) <= 5:
        raise ValueError("USB端口信息不完整")
    value = bus << 24
    for index, port in enumerate(ports):
        if type(port) is not int or not 1 <= port <= 15:
            raise ValueError("USB端口号超出范围")
        value |= port << (20 - 4 * index)
    return value
