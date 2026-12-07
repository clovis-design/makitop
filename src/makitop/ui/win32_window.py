"""Réglages Windows de la fenêtre sans bordure native (coins arrondis, zone de travail, curseur).

Chaque fonction ne fait rien hors de Windows et ignore les erreurs : ces réglages sont
cosmétiques, l'application doit fonctionner sans eux (Windows 10, Linux, macOS).
"""

import ctypes
import functools
import logging
import os
import sys

log = logging.getLogger(__name__)

_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWCP_ROUND = 2
_DWMWA_BORDER_COLOR = 34
_MONITOR_DEFAULTTONEAREST = 2
_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010
_SWP_FRAMECHANGED = 0x0020

# Cadre natif invisible : Windows garde le redimensionnement, Aero Snap, etc.
_GWL_STYLE = -16
_GWLP_WNDPROC = -4
_WS_POPUP = 0x80000000
_WS_CAPTION = 0x00C00000
_WS_SYSMENU = 0x00080000
_WS_THICKFRAME = 0x00040000
_WS_MINIMIZEBOX = 0x00020000
_WS_MAXIMIZEBOX = 0x00010000
_FRAME_STYLE = _WS_CAPTION | _WS_SYSMENU | _WS_THICKFRAME | _WS_MINIMIZEBOX | _WS_MAXIMIZEBOX
_WM_GETMINMAXINFO = 0x0024
_WM_STYLECHANGING = 0x007C
_WM_NCCALCSIZE = 0x0083
_WM_NCHITTEST = 0x0084
_WM_NCACTIVATE = 0x0086
_WM_NCLBUTTONDOWN, _WM_NCLBUTTONUP, _WM_NCLBUTTONDBLCLK = 0x00A1, 0x00A2, 0x00A3
_WM_LBUTTONUP = 0x0202
_VK_LBUTTON = 0x01
_HTCLIENT, _HTCAPTION, _HTMAXBUTTON = 1, 2, 9
_HTLEFT, _HTRIGHT, _HTTOP, _HTTOPLEFT, _HTTOPRIGHT = 10, 11, 12, 13, 14
_HTBOTTOM, _HTBOTTOMLEFT, _HTBOTTOMRIGHT = 15, 16, 17
_SW_MAXIMIZE, _SW_RESTORE = 3, 9
# (gauche, droite, haut, bas) -> zone de redimensionnement
_EDGE_HITS = {
    (True, False, True, False): _HTTOPLEFT, (False, True, True, False): _HTTOPRIGHT,
    (True, False, False, True): _HTBOTTOMLEFT, (False, True, False, True): _HTBOTTOMRIGHT,
    (True, False, False, False): _HTLEFT, (False, True, False, False): _HTRIGHT,
    (False, False, True, False): _HTTOP, (False, False, False, True): _HTBOTTOM,
}
# Références gardées en vie : si le ramasse-miettes libère la procédure, Windows plante.
_installed: dict[int, object] = {}
_max_pressed: set[int] = set()  # fenêtres dont le bouton agrandir est enfoncé
_frame_paused: set[int] = set()  # fenêtres en plein écran : cadre non imposé


@functools.cache
def _user32():
    if sys.platform != "win32":
        return None
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    return user32


@functools.cache
def _frame_api():
    """Fonctions Win32 du cadre natif (sous-classement de la procédure de fenêtre)."""
    user32 = _user32()
    if user32 is None:
        return None
    from ctypes import wintypes

    lresult = ctypes.c_ssize_t
    wndproc = ctypes.WINFUNCTYPE(lresult, wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                 wintypes.LPARAM)
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                       wintypes.WPARAM, wintypes.LPARAM]
    user32.CallWindowProcW.restype = lresult
    user32.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.IsZoomed.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                    wintypes.LPARAM]
    user32.SendMessageW.restype = lresult
    return user32, wndproc


def enable_dpi_awareness() -> None:
    """Déclare le processus « DPI aware », à appeler avant de créer la fenêtre.

    Sans cela, sur un écran mis à l'échelle (125 %, 150 %...), Windows dessine la fenêtre
    à 100 % puis étire l'image : tout le texte devient flou. Ici, Dear PyGui dessine
    directement aux pixels réels de l'écran.
    """
    if sys.platform != "win32":
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 (Windows 10 1703+)
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            log.warning("Impossible d'activer la prise en charge du DPI")


@functools.cache
def dpi_scale() -> float:
    """Mise à l'échelle de Windows (1.0 à 100 %, 1.25 à 125 %...) ; 1.0 hors de Windows."""
    if sys.platform != "win32":
        return 1.0
    try:
        return max(1.0, ctypes.windll.user32.GetDpiForSystem() / 96)
    except (AttributeError, OSError):
        return 1.0


def find_hwnd(title_prefix: str) -> int | None:
    """Fenêtre visible de ce processus dont le titre commence par `title_prefix`."""
    user32 = _user32()
    if user32 is None:
        return None
    from ctypes import wintypes

    found = []
    pid = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            text = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, text, 256)
            if text.value.startswith(title_prefix):
                found.append(hwnd)
                return False
        return True

    try:
        user32.EnumWindows(visit, 0)
    except OSError:
        log.exception("Fenêtre introuvable")
    return found[0] if found else None


def style_window(hwnd: int | None, border_rgb: tuple[int, int, int]) -> None:
    """Coins arrondis et bordure fine colorée (Windows 11 ; ignoré ailleurs)."""
    if hwnd is None or sys.platform != "win32":
        return
    try:
        dwmapi = ctypes.WinDLL("dwmapi")
        r, g, b = border_rgb[:3]
        for attribute, value in ((_DWMWA_WINDOW_CORNER_PREFERENCE, _DWMWCP_ROUND),
                                 (_DWMWA_BORDER_COLOR, r | (g << 8) | (b << 16))):
            data = ctypes.c_int(value)
            dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attribute,
                                         ctypes.byref(data), ctypes.sizeof(data))
    except OSError:
        log.info("Style DWM indisponible (Windows 10 ou antérieur ?)")


def work_area(hwnd: int | None) -> tuple[int, int, int, int] | None:
    """(x, y, largeur, hauteur) de l'écran de la fenêtre, sans la barre des tâches."""
    user32 = _user32()
    if user32 is None or hwnd is None:
        return None
    from ctypes import wintypes

    class MonitorInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    info = MonitorInfo(cbSize=ctypes.sizeof(MonitorInfo))
    monitor = user32.MonitorFromWindow(hwnd, _MONITOR_DEFAULTTONEAREST)
    if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    rect = info.rcWork
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


def maximized_inset(hwnd: int | None) -> int:
    """Largeur (px) de fenêtre hors de l'écran sur chaque bord quand elle est agrandie.

    Windows fait déborder une fenêtre agrandie de l'épaisseur de son cadre ; la zone
    cliente couvrant toute la fenêtre (voir `install_native_frame`), l'interface doit
    laisser cette marge vide tout autour. 0 si la fenêtre n'est pas agrandie.
    """
    if hwnd is None or not is_zoomed(hwnd):
        return 0
    area, rect = work_area(hwnd), window_rect(hwnd)
    if area is None or rect is None:
        return 0
    return max(0, area[0] - rect[0], area[1] - rect[1])


def window_rect(hwnd: int | None) -> tuple[int, int, int, int] | None:
    """(x, y, largeur, hauteur) réels de la fenêtre."""
    user32 = _user32()
    if user32 is None or hwnd is None:
        return None
    from ctypes import wintypes

    rect = wintypes.RECT()
    if not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
        return None
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


def set_window_rect(hwnd: int | None, x: int, y: int, width: int | None = None,
                    height: int | None = None) -> bool:
    """Déplace (et redimensionne si une taille est donnée) la fenêtre.

    Dear PyGui décale l'abscisse demandée à set_viewport_pos ; on passe donc par Windows.
    Renvoie False hors Windows, l'appelant utilise alors l'API de Dear PyGui.
    """
    user32 = _user32()
    if user32 is None or hwnd is None:
        return False
    from ctypes import wintypes

    flags = _SWP_NOZORDER | _SWP_NOACTIVATE | (_SWP_NOSIZE if width is None else 0)
    return bool(user32.SetWindowPos(wintypes.HWND(hwnd), None, int(x), int(y),
                                    int(width or 0), int(height or 0), flags))


def cursor_pos() -> tuple[int, int] | None:
    """Position du curseur à l'écran : stable même quand la fenêtre bouge sous lui."""
    user32 = _user32()
    if user32 is None:
        return None
    from ctypes import wintypes

    point = wintypes.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)):
        return None
    return point.x, point.y


# --- Cadre natif invisible -------------------------------------------------------------

def install_native_frame(hwnd: int | None, zone, edge: int,
                         min_size: tuple[int, int]) -> bool:
    """Rend à la fenêtre sans bordure le comportement d'une fenêtre Windows normale.

    La fenêtre retrouve un cadre natif (redimensionnable, agrandissable), mais sa zone
    cliente le recouvre entièrement : rien de natif n'est dessiné. On indique ensuite à
    Windows où se trouvent les bords et la barre de titre (`WM_NCHITTEST`), si bien qu'il
    gère lui-même le redimensionnement par les quatre bords et les coins, le déplacement,
    le double-clic, Aero Snap (glisser en haut de l'écran pour agrandir, glisser une
    fenêtre agrandie pour la restaurer, glisser sur un côté) et les raccourcis Win + flèches.

    `zone(x, y)` dit ce qu'il y a sous un point (coordonnées clientes) : "caption" (partie
    libre de la barre de titre), "maximize" (bouton agrandir) ou None (contenu de
    l'application). Elle est appelée par Windows et ne doit donc pas appeler Dear PyGui.

    Le bouton agrandir est annoncé comme tel à Windows (`HTMAXBUTTON`), ce qui affiche le
    menu Snap Layouts de Windows 11 à son survol. Dear PyGui ne reçoit alors plus la souris
    sur ce bouton : son clic est géré ici, et son survol se lit avec `maximize_button_state`.
    Renvoie False hors Windows : l'appelant garde alors sa gestion manuelle.
    """
    api = _frame_api()
    if api is None or hwnd is None:
        return False
    if hwnd in _installed:
        apply_frame_style(hwnd)
        return True
    user32, wndproc_type = api
    from ctypes import wintypes

    class StyleStruct(ctypes.Structure):
        _fields_ = [("styleOld", wintypes.DWORD), ("styleNew", wintypes.DWORD)]

    class MinMaxInfo(ctypes.Structure):
        _fields_ = [("ptReserved", wintypes.POINT), ("ptMaxSize", wintypes.POINT),
                    ("ptMaxPosition", wintypes.POINT), ("ptMinTrackSize", wintypes.POINT),
                    ("ptMaxTrackSize", wintypes.POINT)]

    previous = user32.GetWindowLongPtrW(hwnd, _GWLP_WNDPROC)
    min_width, min_height = min_size

    def default(h, msg, wparam, lparam):
        return user32.CallWindowProcW(previous, h, msg, wparam, lparam)

    def hit_test(h, lparam) -> int:
        point = wintypes.POINT(ctypes.c_short(lparam & 0xFFFF).value,
                               ctypes.c_short((lparam >> 16) & 0xFFFF).value)
        user32.ScreenToClient(h, ctypes.byref(point))
        rect = wintypes.RECT()
        user32.GetClientRect(h, ctypes.byref(rect))
        x, y = point.x, point.y
        # Pas de bords en plein écran (cadre retiré) ni quand la fenêtre est agrandie.
        resizable = user32.GetWindowLongPtrW(h, _GWL_STYLE) & _WS_THICKFRAME
        if resizable and not user32.IsZoomed(h):
            hit = _EDGE_HITS.get((x < edge, x >= rect.right - edge,
                                  y < edge, y >= rect.bottom - edge))
            if hit is not None:
                return hit
        return {"caption": _HTCAPTION, "maximize": _HTMAXBUTTON}.get(zone(x, y), _HTCLIENT)

    def procedure(h, msg, wparam, lparam):
        try:
            if msg == _WM_NCCALCSIZE:
                # Zone cliente = fenêtre entière : le cadre natif devient invisible. Même
                # agrandie, où Windows fait déborder la fenêtre de l'écran de l'épaisseur
                # du cadre : Dear PyGui dessine une image de la taille de la fenêtre, et une
                # zone cliente plus petite forcerait Windows à la réduire en sautant des
                # colonnes et des lignes de pixels (lettres coupées). L'interface se
                # décale donc elle-même dans la partie visible (voir `maximized_inset`).
                return 0
            if (msg == _WM_STYLECHANGING and wparam & 0xFFFFFFFF == _GWL_STYLE & 0xFFFFFFFF
                    and h not in _frame_paused):
                # GLFW (sous Dear PyGui) réécrit le style de sa fenêtre sans bordure en
                # WS_POPUP, sans cadre redimensionnable : Windows ne proposerait plus aucun
                # bord. On remet le cadre dans le nouveau style avant qu'il ne s'applique.
                styles = StyleStruct.from_address(lparam)
                styles.styleNew = (styles.styleNew & ~_WS_POPUP) | _FRAME_STYLE
            if msg == _WM_NCHITTEST:
                return hit_test(h, lparam)
            if msg in (_WM_NCLBUTTONDOWN, _WM_NCLBUTTONDBLCLK) and wparam == _HTMAXBUTTON:
                # Géré ici : Windows dessinerait sinon son ancien bouton par-dessus.
                _max_pressed.add(h)
                return 0
            if msg == _WM_NCLBUTTONUP and wparam == _HTMAXBUTTON:
                if h in _max_pressed:
                    _max_pressed.discard(h)
                    user32.ShowWindow(h, _SW_RESTORE if user32.IsZoomed(h) else _SW_MAXIMIZE)
                return 0
            if msg in (_WM_NCLBUTTONDOWN, _WM_NCLBUTTONUP, _WM_LBUTTONUP):
                # Appui ou relâchement ailleurs : un clic commencé sur le bouton est annulé.
                # Uniquement par messages : l'état physique du bouton de la souris change
                # avant que le relâchement n'arrive ici, et annulerait les vrais clics.
                _max_pressed.discard(h)
            if msg == _WM_NCACTIVATE:
                # -1 : Windows ne redessine pas la barre native en changeant de fenêtre.
                return default(h, msg, wparam, -1)
            if msg == _WM_GETMINMAXINFO:
                result = default(h, msg, wparam, lparam)
                info = MinMaxInfo.from_address(lparam)
                info.ptMinTrackSize.x = max(info.ptMinTrackSize.x, min_width)
                info.ptMinTrackSize.y = max(info.ptMinTrackSize.y, min_height)
                return result
        except Exception:
            log.exception("Message fenêtre %#x non géré", msg)
        return default(h, msg, wparam, lparam)

    proc = wndproc_type(procedure)
    _installed[hwnd] = proc
    user32.SetWindowLongPtrW(hwnd, _GWLP_WNDPROC, ctypes.cast(proc, ctypes.c_void_p).value)
    apply_frame_style(hwnd)
    return True


def keep_frame(hwnd: int | None, keep: bool) -> None:
    """Impose (ou non, pendant le plein écran) le cadre natif à chaque changement de style."""
    if hwnd is None:
        return
    if keep:
        _frame_paused.discard(hwnd)
    else:
        _frame_paused.add(hwnd)


def apply_frame_style(hwnd: int | None) -> None:
    """(Ré)applique le style de cadre natif ; Dear PyGui le modifie en sortant du plein
    écran."""
    api = _frame_api()
    if api is None or hwnd is None:
        return
    user32, _ = api
    style = user32.GetWindowLongPtrW(hwnd, _GWL_STYLE)
    user32.SetWindowLongPtrW(hwnd, _GWL_STYLE, (style & ~_WS_POPUP) | _FRAME_STYLE)
    user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, _SWP_FRAMECHANGED | _SWP_NOMOVE
                        | _SWP_NOSIZE | _SWP_NOZORDER | _SWP_NOACTIVATE)
    try:
        # Une ligne de cadre DWM dans la zone cliente garde l'ombre portée de la fenêtre.
        class Margins(ctypes.Structure):
            _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int),
                        ("top", ctypes.c_int), ("bottom", ctypes.c_int)]

        ctypes.WinDLL("dwmapi").DwmExtendFrameIntoClientArea(
            ctypes.c_void_p(hwnd), ctypes.byref(Margins(0, 0, 1, 0)))
    except OSError:
        log.info("Ombre DWM indisponible")


def maximize_button_state(hwnd: int | None) -> str | None:
    """"pressed", "hover" ou None : état du bouton agrandir, que Dear PyGui ne voit plus."""
    api = _frame_api()
    if api is None or hwnd not in _installed:
        return None
    user32, _ = api
    from ctypes import wintypes

    point = wintypes.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)) or user32.WindowFromPoint(point) != hwnd:
        return None
    # Même test que Windows (bords prioritaires), par la procédure installée.
    lparam = (point.y & 0xFFFF) << 16 | (point.x & 0xFFFF)
    if user32.SendMessageW(hwnd, _WM_NCHITTEST, 0, lparam) != _HTMAXBUTTON:
        return None
    # L'état physique ne sert qu'à l'apparence : un clic relâché hors de la fenêtre ne
    # laisse pas le bouton dessiné enfoncé.
    held = user32.GetAsyncKeyState(_VK_LBUTTON) & 0x8000
    return "pressed" if hwnd in _max_pressed and held else "hover"


def is_zoomed(hwnd: int | None) -> bool:
    """La fenêtre est-elle agrandie (au sens de Windows, y compris par Aero Snap) ?"""
    api = _frame_api()
    return bool(api and hwnd and api[0].IsZoomed(hwnd))


def set_zoomed(hwnd: int | None, zoomed: bool) -> bool:
    """Agrandit ou restaure comme le bouton natif. False hors Windows."""
    api = _frame_api()
    if api is None or hwnd is None:
        return False
    api[0].ShowWindow(hwnd, _SW_MAXIMIZE if zoomed else _SW_RESTORE)
    return True
