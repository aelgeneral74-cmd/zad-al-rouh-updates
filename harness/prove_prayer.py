"""Prove the prayer-times screen computes on an installed APK.

Opens the app, reaches the prayer screen (by its nav label, or by tapping the
second slot of the bottom bar when the accessibility tree has no label), then
asserts the screen shows the calculation method, all five prayers and clock
times, with neither failure string. Writes its own dumps and screenshots and
exits non-zero when the screen is still empty.
"""
import re
import subprocess
import sys
import time
import pathlib

SHOTS = pathlib.Path('shots')
SHOTS.mkdir(exist_ok=True)


def adb(*args, timeout=120):
    p = subprocess.run(['adb', *args], capture_output=True, text=True, timeout=timeout)
    return p.stdout


def dump(name):
    adb('shell', 'uiautomator', 'dump', '/sdcard/ui.xml')
    xml = adb('shell', 'cat', '/sdcard/ui.xml')
    (SHOTS / name).write_text(xml, encoding='utf-8')
    return xml


def labels(xml):
    texts = re.findall(r'text="([^"]*)"', xml) + re.findall(r'content-desc="([^"]*)"', xml)
    return ' '.join(texts)


def tap_label(xml, want):
    for m in re.finditer(r'<node[^>]*>', xml):
        tag = m.group(0)
        text = re.search(r'text="([^"]*)"', tag)
        desc = re.search(r'content-desc="([^"]*)"', tag)
        bounds = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        label = ((text.group(1) if text else '') + ' ' + (desc.group(1) if desc else '')).strip()
        if want in label and bounds:
            x1, y1, x2, y2 = map(int, bounds.groups())
            adb('shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2))
            print('TAP_LABEL', label)
            return True
    return False


def tap_prayer_slot():
    size = adb('shell', 'wm', 'size')
    m = re.search(r'(\d+)x(\d+)', size)
    if not m:
        return False
    w, h = int(m.group(1)), int(m.group(2))
    adb('shell', 'input', 'tap', str(w * 3 // 10), str(h - h // 30))
    print('TAP_SLOT', w, h)
    return True


def screen_problems(xml):
    blob = labels(xml)
    problems = []
    if 'طريقة غير محددة' in blob or 'no method chosen' in blob:
        problems.append('method row still says "no method chosen"')
    if 'تعذر حساب المواقيت' in blob or 'Could not calculate' in blob:
        problems.append('calculation error message still on screen')
    if 'الهيئة المصرية العامة للمساحة' not in blob:
        problems.append('the Egyptian method is not named on screen')
    for ar, key in (('الفجر', 'fajr'), ('الظهر', 'dhuhr'), ('العصر', 'asr'),
                    ('المغرب', 'maghrib'), ('العشاء', 'isha')):
        if ar not in blob:
            problems.append('prayer row missing: ' + key)
    if len(re.findall(r'\b(\d{1,2}:\d{2})\s*(ص|م|AM|PM)\b', blob)) < 5:
        problems.append('fewer than five clock times drawn')
    return problems


def main():
    adb('shell', 'am', 'force-stop', 'com.quran.trial')
    adb('shell', 'am', 'start', '-n', 'com.quran.trial/.MainActivity')
    time.sleep(20)
    xml = dump('home.xml')
    reached = tap_label(xml, 'المواقيت')
    if not reached:
        print('NAV_LABEL not in the tree, tapping the prayer slot')
        tap_prayer_slot()
    time.sleep(15)
    xml = dump('prayer-times.xml')
    problems = screen_problems(xml)
    if problems:
        print('RETRY after the screen settles')
        time.sleep(15)
        xml = dump('prayer-times-retry.xml')
        problems = screen_problems(xml)
    shot = subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True)
    (SHOTS / 'prayer-times.png').write_bytes(shot.stdout)
    (SHOTS / 'logcat.txt').write_text(adb('logcat', '-d'), encoding='utf-8')
    if problems:
        for p in problems:
            print('PRAYER_FAIL', p)
        sys.exit(1)
    print('PRAYER_OK the screen computed with the default method and all five prayers')


main()
