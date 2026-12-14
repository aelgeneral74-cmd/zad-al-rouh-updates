"""Check the prayer-times screen really computed: five prayers with times, the method named,
and neither failure string on screen. Exits non-zero when the screen is still empty."""
import re, sys, pathlib

xml = pathlib.Path(sys.argv[1]).read_text(encoding='utf-8', errors='replace')
texts = [t for t in re.findall(r'text="([^"]*)"', xml)] + [d for d in re.findall(r'content-desc="([^"]*)"', xml)]
blob = ' '.join(texts)

fail = []
if 'طريقة غير محددة' in blob or 'no method chosen' in blob:
    fail.append('method row still says "no method chosen"')
if 'تعذر حساب المواقيت' in blob or 'Could not calculate' in blob:
    fail.append('calculation error message still on screen')
if 'الهيئة المصرية العامة للمساحة' not in blob:
    fail.append('default method (Egyptian General Authority of Survey) not shown')

names = {'الفجر': 'fajr', 'الشروق': 'sunrise', 'الظهر': 'dhuhr', 'العصر': 'asr', 'المغرب': 'maghrib', 'العشاء': 'isha'}
found = {}
for ar, key in names.items():
    if ar in blob:
        found[key] = True
for key in ('fajr', 'dhuhr', 'asr', 'maghrib', 'isha'):
    if key not in found:
        fail.append('prayer row missing: ' + key)

times = re.findall(r'\b(\d{1,2}:\d{2})\s*(ص|م|AM|PM)\b', blob)
if len(times) < 5:
    fail.append('fewer than five clock times drawn (%d)' % len(times))

print('PRAYER_SCREEN times_found=%d rows=%s' % (len(times), ','.join(sorted(found))))
if fail:
    for f in fail:
        print('PRAYER_FAIL', f)
    sys.exit(1)
print('PRAYER_OK screen computed with the default method and all five prayers shown')
