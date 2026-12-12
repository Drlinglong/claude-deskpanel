"""Minimal driver for the Turing/TURZX 8.8" rev C panel (CT88INCH, ROM chs_88inch.dev1_rom1.90).

Protocol after mathoudebine/turing-smart-screen-python, library/lcd/lcd_comm_rev_c.py (GPL-3.0).
Display, device playback and explicit storage commands. The panel is 480x1920
natively. We work in landscape 1920x480.
"""
import re
import time
import numpy as np
import serial
from serial.tools.list_ports import comports
from PIL import Image

W, H = 1920, 480  # landscape
NATIVE_W = 480    # native width (short side)
_STATUS = re.compile(rb'(?:^|\|)needReSend:[01]\|renderCnt:\d+(\||$)')
_QUIET = 0.004  # only needed for a bare, variable-length number with no delimiter


def _pad(msg: bytes, fill: int = 0) -> bytes:
    r = len(msg) % 250
    return msg if r == 0 else msg + bytes([fill]) * (250 - r)


def _chunk249(data) -> bytes:
    """Every 249 bytes of payload get a 0x00 separator so each block is 250 bytes."""
    import numpy as np
    a = np.frombuffer(bytes(data) if not isinstance(data, (bytes, bytearray)) else data, np.uint8)
    n = len(a)
    k = -(-n // 249)
    padded = np.zeros(k * 249, np.uint8)
    padded[:n] = a
    out = np.zeros((k, 250), np.uint8)
    out[:, :249] = padded.reshape(k, 249)
    # the last block keeps only its real bytes and no separator after it
    return out.reshape(-1)[: n + k - 1].tobytes()


def find_port() -> str:
    for p in comports():
        if p.vid == 0x0525 and p.pid == 0xA4A7:
            return p.device
    for p in comports():  # asleep: opening the MCU port wakes it
        if p.serial_number == 'CT88INCH':
            try:
                serial.Serial(p.device, 115200, timeout=1, rtscts=True).close()
            except serial.SerialException:
                pass
    time.sleep(2)
    for p in comports():
        if p.vid == 0x0525 and p.pid == 0xA4A7:
            return p.device
    raise RuntimeError('panel not found')


class Panel:
    fast_display = True

    def __init__(self, port: str | None = None):
        self.s = serial.Serial(port or find_port(), 115200, timeout=2, rtscts=True, write_timeout=10)
        self.count = 0
        self.s.reset_input_buffer()
        self._send(bytes((0x01, 0xEF, 0x69, 0, 0, 0, 1, 0, 0, 0, 0xC5, 0xD3)))
        self.id = self.s.read(23).decode(errors='ignore').strip('\x00')
        self.s.reset_input_buffer()
        if not self.id.startswith('chs_'):
            self.s.close()  # release the port now, not whenever the object is collected
            raise RuntimeError(f'unexpected HELLO answer {self.id!r}')

    def _send(self, msg: bytes, fill: int = 0, read: int = 0):
        self.s.write(_pad(msg, fill))
        if read:
            return self.s.read(read)

    def _reply(self, wait: float = 2.0, want: str = '') -> str:
        """Read an ASCII reply until `want` shows up, or until the line goes quiet."""
        end, out = time.time() + wait, b''
        while time.time() < end:
            n = self.s.in_waiting
            if n:
                out += self.s.read(n)
                if want and want.encode() in out:
                    if want == 'play_video_success' and self.play_ack is None:
                        self.play_ack = time.monotonic()
                    # the field may still be arriving in another USB packet: read on until 30 ms of quiet
                    end = min(end, time.time() + 0.03)
            elif out and not want:
                time.sleep(0.05)
                if not self.s.in_waiting:
                    break
            else:
                time.sleep(0.02)
        return out.replace(b'\x00', b'').decode(errors='replace')

    def _display_reply(self, wait: float, want: str) -> str:
        """Fixed ACKs are complete immediately. A status can end with digits or |theme:... ."""
        if not self.fast_display:
            return self._reply(wait, want)
        token = want.encode('ascii')
        deadline = time.monotonic() + wait
        out = bytearray()
        quiet_until = None
        while time.monotonic() < deadline:
            n = self.s.in_waiting
            if not n:
                if quiet_until is not None and time.monotonic() >= quiet_until:
                    break
                time.sleep(0.001)
                continue
            out.extend(self.s.read(n).replace(b'\x00', b''))
            if want == 'renderCnt':
                match = _STATUS.search(out)
                if match and match[1]:
                    break
                quiet_until = time.monotonic() + _QUIET if match else None
            elif token in out:
                if want == 'play_video_success':
                    self.play_ack = time.monotonic()
                break
        return out.decode(errors='replace')

    def _path_cmd(self, op: int, path: str, loop: int = 0, extra: bytes = b'') -> bytes:
        b = path.encode('ascii')
        return bytes((op, 0xEF, 0x69)) + len(b).to_bytes(4, 'big') + bytes((loop, 0, 0)) + b + extra

    # --- display -------------------------------------------------------------------------------
    def brightness(self, pct: int):
        self._send(bytes((0x7B, 0xEF, 0x69, 0, 0, 0, 1, 0, 0, 0, int(pct * 255 / 100))))

    def status(self) -> str:
        self.s.reset_input_buffer()
        self._send(bytes((0xCF, 0xEF, 0x69, 0, 0, 0, 1)))
        return self._display_reply(1.0, 'renderCnt')

    @staticmethod
    def _bgra(img: Image.Image) -> bytes:
        return (img if img.mode == 'RGBA' else img.convert('RGBA')).tobytes('raw', 'BGRA')

    def full(self, img: Image.Image, prepare: bool = True) -> str:
        """A whole 1920x480 layer (about 3.7 MB). RGBA keeps its alpha: over a playing video,
        A=0 shows the video and A=255 covers it."""
        native = img.rotate(270, expand=True)  # landscape -> 480x1920
        if prepare:
            self._send(bytes((0x86, 0xEF, 0x69, 0, 0, 0, 1)))
        self._send(bytes((0x2C,)), fill=0x2C)
        self._send(bytes((0xC8, 0xEF, 0x69, 0x00, 0x38, 0x40)) + int(NATIVE_W * NATIVE_W / 64).to_bytes(2, 'big'))
        self.s.reset_input_buffer()
        self._send(_chunk249(self._bgra(native)))
        r = self._display_reply(3.0, 'full_png_sucess')
        self.count = 0  # the panel restarts its expected update count after a full frame
        return r

    def records(self, raw: bytes, *, query: bool = True) -> str | None:
        """Send one sequenced update. A short batch may share its final status query."""
        raw = bytes(raw)
        size = (len(raw) + 2).to_bytes(3, 'big')
        head = bytes((0xCC, 0xEF, 0x69, 0x00)) + size + b'\x00' * 3 + self.count.to_bytes(4, 'big')
        # the EF 69 terminator belongs to the 249-byte data stream: chunk it with the records
        # (turing-smart-screen-python PR #1149), or the panel sticks at needReSend:1
        body = _pad(_chunk249(raw + b'\xef\x69'))
        start = time.monotonic()
        self._send(head)
        self._send(body)
        sent = time.monotonic()
        self.count += 1
        reply = self.status() if query else None
        self.last_update = (start, sent, time.monotonic() if query else sent)
        return reply

    def patch(self, img: Image.Image, x: int, y: int) -> str:
        """A box at (x, y) in landscape coordinates, sent row by row."""
        native = img.rotate(270, expand=True)
        x0, y0 = x, H - y - native.width
        px = self._bgra(native)
        row = native.width * 4
        raw = bytearray()
        for h in range(native.height):
            raw += int((x0 + h) * NATIVE_W + y0).to_bytes(3, 'big')
            raw += int(native.width).to_bytes(2, 'big')
            raw += px[h * row:(h + 1) * row]
        return self.records(bytes(raw))

    # --- storage and the panel's own video player ---------------------------------------------
    def space(self) -> str:
        self.s.reset_input_buffer()
        self._send(bytes((0x64, 0xEF, 0x69, 0, 0, 0, 1)))
        return self._reply(2.0)

    def flash_free(self) -> int:
        """Free bytes in the built-in flash (/mnt/UDISK). The reply is six '-'-separated KiB counts:
        flash total, used, free, then the same for the TF card; the vendor keeps 512 KiB back."""
        parts = self.space().strip().split('-')
        if len(parts) < 3 or not parts[2].strip().isdigit():
            raise RuntimeError(f"unexpected space reply {parts!r}")
        return max(0, int(parts[2]) - 512) * 1024

    def delete(self, path: str) -> None:
        """Delete one of our own clips. Anything else on the panel is not ours to touch."""
        name = path.rsplit('/', 1)[-1]
        if not (path.startswith('/mnt/UDISK/video/claude-') and name.endswith('.mp4') and '/' not in name):
            raise ValueError(f"refusing to delete {path}")
        self._send(self._path_cmd(0x66, path))
        time.sleep(0.3)
        self.s.reset_input_buffer()

    def listdir(self, path: str) -> str:
        self.s.reset_input_buffer()
        self._send(self._path_cmd(0x65, path))
        return self._reply(2.0)

    def size(self, path: str) -> int:
        self.s.reset_input_buffer()
        self._send(self._path_cmd(0x6E, path))
        r = self._reply(2.0).strip()
        return int(r) if r.isdigit() else -1

    def stop_video(self) -> None:
        """Stop only the video player (0x79): the quick way to hand over to another clip.
        Measured: a following play() lands about 0.09 s after this, against 0.32 s after stop_media()."""
        self._send(bytes((0x79, 0xEF, 0x69, 0, 0, 0, 1)))
        time.sleep(0.03)
        self.s.reset_input_buffer()

    def stop_media(self) -> str:
        self._send(bytes((0x79, 0xEF, 0x69, 0, 0, 0, 1)))
        time.sleep(0.2)
        self.s.reset_input_buffer()
        self._send(bytes((0x96, 0xEF, 0x69, 0, 0, 0, 1)))
        return self._reply(3.0, want='media_stop')

    def upload(self, local: str, path: str) -> int:
        data = open(local, 'rb').read()
        self.s.reset_input_buffer()
        self._send(self._path_cmd(0x6F, path, extra=len(data).to_bytes(4, 'little')))
        r = self._reply(3.0, want='create_success')
        if 'create_success' not in r:
            raise RuntimeError(f'upload refused: {r!r}')
        body = _pad(_chunk249(data))
        piece = 250 * 1024  # whole 250-byte blocks; flash writes are slower than the display path
        old_timeout, self.s.write_timeout = self.s.write_timeout, 30
        try:
            for i in range(0, len(body), piece):
                self.s.write(body[i:i + piece])
        finally:
            self.s.write_timeout = old_timeout
        r = self._reply(120.0, want='file_rev_done')
        got = self.size(path)
        if got != len(data):
            raise RuntimeError(f'size mismatch: sent {len(data)}, panel has {got} ({r!r})')
        return got

    def play(self, path: str, loop: bool = True) -> str:
        self.s.reset_input_buffer()
        self.play_ack = None
        self._send(self._path_cmd(0x78, path, loop=1 if loop else 0))
        self.play_sent = time.monotonic()
        return self._display_reply(6.0, 'play_video_success')

    def close(self):
        self.s.close()
