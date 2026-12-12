"""Read the Windows driver classification and connection aliases for NICs."""

import winreg


NET_CLASS = "{4d36e972-e325-11ce-bfc1-08002be10318}"
CONTROL = r"SYSTEM\CurrentControlSet\Control"
NCF_PHYSICAL = 0x4


def physical_interfaces():
    names = set()
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{CONTROL}\Class\{NET_CLASS}") as devices:
        for index in range(winreg.QueryInfoKey(devices)[0]):
            device = winreg.EnumKey(devices, index)
            if not device.isdecimal():
                continue
            try:
                with winreg.OpenKey(devices, device, 0, winreg.KEY_QUERY_VALUE) as key:
                    flags, _ = winreg.QueryValueEx(key, "Characteristics")
                    if not flags & NCF_PHYSICAL:
                        continue
                    guid, _ = winreg.QueryValueEx(key, "NetCfgInstanceId")
                path = rf"{CONTROL}\Network\{NET_CLASS}\{guid}\Connection"
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_QUERY_VALUE) as key:
                    alias, _ = winreg.QueryValueEx(key, "Name")
                    names.add(alias)
            except FileNotFoundError:
                # The adapter may be absent or have no configured connection.
                continue
    return names
