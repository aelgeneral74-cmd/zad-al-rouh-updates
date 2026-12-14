"""Tap the first UI node whose text or content-description contains the given string."""
import re, subprocess, sys, time

want = sys.argv[1]
subprocess.run(['adb', 'shell', 'uiautomator', 'dump', '/sdcard/ui.xml'], check=False,
               stdout=subprocess.DEVNULL)
xml = subprocess.run(['adb', 'shell', 'cat', '/sdcard/ui.xml'], capture_output=True, text=True).stdout
best = None
for m in re.finditer(r'<node[^>]*>', xml):
    tag = m.group(0)
    text = re.search(r'text="([^"]*)"', tag)
    desc = re.search(r'content-desc="([^"]*)"', tag)
    bounds = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
    label = ((text.group(1) if text else '') + ' ' + (desc.group(1) if desc else '')).strip()
    if want in label and bounds:
        x1, y1, x2, y2 = map(int, bounds.groups())
        best = ((x1 + x2) // 2, (y1 + y2) // 2, label)
        break
if not best:
    print('TAP_TEXT not found:', want)
    sys.exit(1)
x, y, label = best
print('TAP_TEXT', label, x, y)
subprocess.run(['adb', 'shell', 'input', 'tap', str(x), str(y)], check=False)
time.sleep(1)
