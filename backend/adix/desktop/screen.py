"""Windows native screen capture and vision diagnostics for ADIX.

Uses native Windows GDI and user32/gdi32 via ctypes to perform ultra-fast (<50ms)
screen captures and active window geometry inspection without any third-party
dependencies (no Pillow, MSS, or OpenCV required).
"""

from __future__ import annotations

import base64
import ctypes
import os
import struct
from ctypes import wintypes
from typing import Any, Dict, Optional

# Windows GDI Constants
SRCCOPY = 0x00CC0020
BI_RGB = 0
DIB_RGB_COLORS = 0
HALFTONE = 4
COLORONCOLOR = 3

SM_CXSCREEN = 0
SM_CYSCREEN = 1
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class ScreenManager:
    """Provides high-performance screen capture and active window diagnostics."""

    def __init__(self) -> None:
        self.is_windows = os.name == "nt"

    def get_display_metrics(self) -> Dict[str, Any]:
        """Returns virtual and primary monitor resolution metrics."""
        if not self.is_windows:
            return {
                "supported": False,
                "primary_width": 1920,
                "primary_height": 1080,
                "virtual_width": 1920,
                "virtual_height": 1080,
            }

        try:
            user32 = ctypes.windll.user32
            pw = user32.GetSystemMetrics(SM_CXSCREEN)
            ph = user32.GetSystemMetrics(SM_CYSCREEN)
            vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
            vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
            vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
            vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)

            return {
                "supported": True,
                "primary_width": pw,
                "primary_height": ph,
                "virtual_x": vx,
                "virtual_y": vy,
                "virtual_width": vw if vw > 0 else pw,
                "virtual_height": vh if vh > 0 else ph,
            }
        except Exception as exc:
            return {
                "supported": False,
                "error": str(exc),
                "primary_width": 1920,
                "primary_height": 1080,
            }

    def get_active_window_info(self) -> Dict[str, Any]:
        """Returns details, bounds, and process name for the active foreground window."""
        if not self.is_windows:
            return {
                "supported": False,
                "title": "Non-Windows Host",
                "hwnd": 0,
                "process_id": 0,
                "rect": {"left": 0, "top": 0, "right": 0, "bottom": 0, "width": 0, "height": 0},
            }

        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return {
                    "supported": True,
                    "title": "None",
                    "hwnd": 0,
                    "process_id": 0,
                    "rect": {"left": 0, "top": 0, "right": 0, "bottom": 0, "width": 0, "height": 0},
                }

            # Window Title
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip() or "Untitled"

            # Window Rect
            rect = RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            w = max(0, rect.right - rect.left)
            h = max(0, rect.bottom - rect.top)

            # Process ID
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

            # Process Name
            proc_name = ""
            try:
                kernel32 = ctypes.windll.kernel32
                PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
                h_proc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
                if h_proc:
                    try:
                        name_buf = ctypes.create_unicode_buffer(1024)
                        size = wintypes.DWORD(1024)
                        if kernel32.QueryFullProcessImageNameW(h_proc, 0, name_buf, ctypes.byref(size)):
                            proc_name = os.path.basename(name_buf.value)
                    finally:
                        kernel32.CloseHandle(h_proc)
            except Exception:
                proc_name = ""

            return {
                "supported": True,
                "title": title,
                "hwnd": int(hwnd),
                "process_id": int(pid.value),
                "process_name": proc_name,
                "rect": {
                    "left": int(rect.left),
                    "top": int(rect.top),
                    "right": int(rect.right),
                    "bottom": int(rect.bottom),
                    "width": int(w),
                    "height": int(h),
                },
            }
        except Exception as exc:
            return {
                "supported": False,
                "error": str(exc),
                "title": "Error",
                "hwnd": 0,
                "process_id": 0,
            }

    def capture_screen(
        self,
        hwnd: Optional[int] = None,
        max_dim: int = 1280,
    ) -> Dict[str, Any]:
        """Captures screen or window into BMP bytes with GDI scaling.

        Returns base64 data URI, dimensions, and capture metadata.
        """
        if not self.is_windows:
            # Fallback stub for unit testing on non-Windows
            dummy_bmp = self._create_blank_bmp(64, 64)
            b64 = base64.b64encode(dummy_bmp).decode("ascii")
            return {
                "success": True,
                "simulated": True,
                "width": 64,
                "height": 64,
                "bytes": len(dummy_bmp),
                "data_url": f"data:image/bmp;base64,{b64}",
                "active_window": self.get_active_window_info(),
            }

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        src_hwnd = hwnd if hwnd else 0
        hdc_screen = user32.GetDC(src_hwnd)
        if not hdc_screen:
            return {"success": False, "error": "Failed to get Device Context (DC)."}

        hdc_mem = None
        hbm = None
        try:
            # Calculate source dimensions
            if src_hwnd == 0:
                src_x = 0
                src_y = 0
                src_w = user32.GetSystemMetrics(SM_CXSCREEN)
                src_h = user32.GetSystemMetrics(SM_CYSCREEN)
            else:
                rect = RECT()
                user32.GetWindowRect(src_hwnd, ctypes.byref(rect))
                src_x = 0
                src_y = 0
                src_w = max(1, rect.right - rect.left)
                src_h = max(1, rect.bottom - rect.top)

            if src_w <= 0 or src_h <= 0:
                return {"success": False, "error": "Invalid capture dimensions."}

            # Scale to max_dim while preserving aspect ratio
            target_w = src_w
            target_h = src_h
            if max(src_w, src_h) > max_dim:
                scale = max_dim / float(max(src_w, src_h))
                target_w = max(1, int(src_w * scale))
                target_h = max(1, int(src_h * scale))

            hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
            hbm = gdi32.CreateCompatibleBitmap(hdc_screen, target_w, target_h)
            gdi32.SelectObject(hdc_mem, hbm)

            # High-quality GDI blit
            gdi32.SetStretchBltMode(hdc_mem, COLORONCOLOR)
            gdi32.StretchBlt(
                hdc_mem,
                0,
                0,
                target_w,
                target_h,
                hdc_screen,
                src_x,
                src_y,
                src_w,
                src_h,
                SRCCOPY,
            )

            # Query DIB bits (32-bit BGRA top-down)
            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = target_w
            bmi.biHeight = -target_h  # Negative for top-down bitmap
            bmi.biPlanes = 1
            bmi.biBitCount = 32
            bmi.biCompression = BI_RGB
            bmi.biSizeImage = target_w * target_h * 4

            pixel_buffer = ctypes.create_string_buffer(bmi.biSizeImage)
            lines_copied = gdi32.GetDIBits(
                hdc_mem,
                hbm,
                0,
                target_h,
                pixel_buffer,
                ctypes.byref(bmi),
                DIB_RGB_COLORS,
            )

            if lines_copied == 0:
                return {"success": False, "error": "Failed to extract DIB pixels from bitmap."}

            # Construct standard BMP file in-memory
            # Header = 14 bytes (BM + size + 0 + 0 + offset 54)
            # Info Header = 40 bytes
            # Total header = 54 bytes
            header_size = 54
            image_size = bmi.biSizeImage
            file_size = header_size + image_size

            bmp_file_header = struct.pack(
                "<2sIHHI",
                b"BM",
                file_size,
                0,
                0,
                header_size,
            )

            # Save as top-down BMP (positive biHeight in file header for compatibility)
            # Note: BMP files historically store bottom-up unless specified, but modern readers support top-down.
            # To maximize browser compatibility, we flip rows or use negative height.
            bmp_info_header = struct.pack(
                "<IiiHHIIiiII",
                40,
                target_w,
                -target_h,  # top-down DIB
                1,
                32,
                0,
                image_size,
                0,
                0,
                0,
                0,
            )

            bmp_bytes = bmp_file_header + bmp_info_header + pixel_buffer.raw

            b64_data = base64.b64encode(bmp_bytes).decode("ascii")
            data_url = f"data:image/bmp;base64,{b64_data}"

            return {
                "success": True,
                "width": target_w,
                "height": target_h,
                "source_width": src_w,
                "source_height": src_h,
                "bytes": len(bmp_bytes),
                "data_url": data_url,
                "active_window": self.get_active_window_info(),
            }
        except Exception as exc:
            return {"success": False, "error": f"Screen capture exception: {exc}"}
        finally:
            if hbm:
                gdi32.DeleteObject(hbm)
            if hdc_mem:
                gdi32.DeleteDC(hdc_mem)
            if hdc_screen:
                user32.ReleaseDC(src_hwnd, hdc_screen)

    @staticmethod
    def _create_blank_bmp(w: int, h: int) -> bytes:
        """Creates a tiny 32-bit test BMP image."""
        img_size = w * h * 4
        file_size = 54 + img_size
        file_header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 54)
        info_header = struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, img_size, 0, 0, 0, 0)
        pixels = b"\x1a\x1a\x24\xff" * (w * h)
        return file_header + info_header + pixels

