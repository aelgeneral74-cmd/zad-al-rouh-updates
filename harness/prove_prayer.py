"""Prove the prayer-times screen computes on an installed APK.

Grants the permissions the app asks for, opens it, dismisses any system dialog,
reaches the prayer screen, uses the phone's location the way a user would, then
asserts the screen names the calculation method and shows all five prayers with
clock times. Writes dumps, a screenshot and the logcat into shots/, and prints
what it saw so a failure is readable from the run log.
"""
import pathlib
import re
import subprocess
import sys
import time

SHOTS = pathlib.Path('shots')
SHOTS.mkdir(exist_ok=True)
PKG = 'com.quran.trial'
PERMS = ('android.permission.ACCESS_FINE_LOCATION',
         'android.permission.ACCESS_COARSE_LOCATION',
         'android.permission.POST_NOTIFICATIONS')


def adb(*args, timeout=180):
    try:
        p = subprocess.run(['adb', *args], capture_output=True, text=True, timeout=timeout)
        return p.stdout
    except Exception as e:  # noqa: BLE001
        return 'ADB_ERROR %r' % (e,)


def dump(name):
    adb('shell', 'uiautomator', 'dump', '/sdcard/ui.xml')
    xml = adb('shell', 'cat', '/sdcard/ui.xml')
    (SHOTS / name).write_text(xml, encoding='utf-8')
    blob = ' '.join(re.findall(r'text="([^"]*)"', xml) + re.findall(r'content-desc="([^"]*)"', xml))
    print('LABELS[%s] %s' % (name, blob[:500]), flush=True)
    return xml, blob


def tap_label(want):
    xml, _ = dump('tap-lookup.xml')
    for m in re.finditer(r'<node[^>]*>', xml):
        tag = m.group(0)
        text = re.search(r'text="([^"]*)"', tag)
        desc = re.search(r'content-desc="([^"]*)"', tag)
        bounds = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        label = ((text.group(1) if text else '') + ' ' + (desc.group(1) if desc else '')).strip()
        if want in label and bounds:
            x1, y1, x2, y2 = map(int, bounds.groups())
            adb('shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2))
            print('TAP_LABEL', label, flush=True)
            return True
    return False


def tap_slot(fraction):
    size = adb('shell', 'wm', 'size')
    m = re.search(r'(\d+)x(\d+)', size)
    if not m:
        return False
    w, h = int(m.group(1)), int(m.group(2))
    adb('shell', 'input', 'tap', str(int(w * fraction)), str(h - max(24, h // 28)))
    print('TAP_SLOT', fraction, w, h, flush=True)
    return True


def clear_dialogs():
    for _ in range(4):
        xml, blob = dump('dialogs.xml')
        if 'Allow' in blob or 'OK' in blob or 'السماح' in blob:
            if tap_label('Allow') or tap_label('السماح') or tap_label('OK'):
                time.sleep(2)
                continue
        return


def prayer_rows(blob):
    return [ar for ar in ('الفجر', 'الظهر', 'العصر', 'المغرب', 'العشاء') if ar in blob]


def main():
    for perm in PERMS:
        print('GRANT', perm, adb('shell', 'pm', 'grant', PKG, perm).strip(), flush=True)
    adb('shell', 'am', 'force-stop', PKG)
    adb('shell', 'am', 'start', '-n', PKG + '/.MainActivity')
    time.sleep(20)
    clear_dialogs()

    if not tap_label('المواقيت'):
        tap_slot(0.3)
    time.sleep(10)
    clear_dialogs()
    xml, blob = dump('prayer-before-location.xml')

    for _ in range(4):
        if prayer_rows(blob):
            break
        if tap_label('استخدام موقع الهاتف') or tap_label('Use the phone'):
            print('TAPPED use phone location', flush=True)
        elif tap_label('المواقيت'):
            print('TAPPED prayer tab again', flush=True)
        else:
            print('NO_PROMPT_FOUND', flush=True)
            break
        time.sleep(12)
        clear_dialogs()
        xml, blob = dump('prayer-after-location.xml')

    for _ in range(6):
        if len(prayer_rows(blob)) >= 5:
            break
        time.sleep(10)
        xml, blob = dump('prayer-wait.xml')

    shot = subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True)
    (SHOTS / 'prayer-times.png').write_bytes(shot.stdout)
    (SHOTS / 'logcat.txt').write_text(adb('logcat', '-d'), encoding='utf-8')

    problems = []
    if 'طريقة غير محددة' in blob or 'no method chosen' in blob:
        problems.append('the method row still says no method chosen')
    if 'تعذر حساب المواقيت' in blob or 'Could not calculate' in blob:
        problems.append('the calculation error message is on screen')
    if 'الهيئة المصرية العامة للمساحة' not in blob:
        problems.append('the Egyptian method is not named on screen')
    rows = prayer_rows(blob)
    for ar in ('الفجر', 'الظهر', 'العصر', 'المغرب', 'العشاء'):
        if ar not in rows:
            problems.append('prayer row missing: ' + ar)
    clocks = re.findall(r'\b(\d{1,2}:\d{2})\s*(ص|م|AM|PM)\b', blob)
    if len(clocks) < 5:
        problems.append('fewer than five clock times drawn (%d)' % len(clocks))
    print('CLOCKS', clocks, flush=True)

    if problems:
        for p in problems:
            print('PRAYER_FAIL', p, flush=True)
        sys.exit(1)
    print('PRAYER_OK rows=%s clocks=%d' % (','.join(rows), len(clocks)), flush=True)


main()
