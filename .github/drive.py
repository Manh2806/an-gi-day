import html, os, re, subprocess, time
os.makedirs('shots', exist_ok=True)
def sh(*a):
    return subprocess.run(['adb', *a], capture_output=True, timeout=60).stdout
def dump():
    for _ in range(4):
        sh('shell', 'uiautomator', 'dump', '/sdcard/d.xml')
        x = sh('exec-out', 'cat', '/sdcard/d.xml').decode('utf-8', 'replace')
        if '<node' in x:
            return html.unescape(x)
        time.sleep(1)
    return ''
def find(text):
    for n in re.findall(r'<node [^>]*>', dump()):
        if re.search(r'(text|content-desc)="[^"]*' + text, n):
            b = list(map(int, re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n).groups()))
            return (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
def wait(text, secs=25):
    end = time.time() + secs
    while time.time() < end:
        p = find(text)
        if p:
            return p
        time.sleep(1)
def tap(text, secs=25):
    p = wait(text, secs)
    print('tap', text, p, flush=True)
    if p:
        sh('shell', 'input', 'tap', str(p[0]), str(p[1]))
    return bool(p)
def shot(name):
    open(f'shots/{name}.png', 'wb').write(sh('exec-out', 'screencap', '-p'))
ok = {}
def launch():
    sh('shell', 'am', 'force-stop', 'vn.angiday.app')
    sh('shell', 'am', 'start', '-W', '-n', 'vn.angiday.app/.MainActivity')
def ui_build():
    m = re.search(rb'ui-build" content="(\d+)', sh('shell', 'run-as', 'vn.angiday.app', 'cat', 'files/index.html'))
    return m and int(m.group(1))
print(sh('install', '-r', 'android/app/build/outputs/apk/debug/app-debug.apk'))
for _ in range(60):  # a freshly booted emulator can take a while to get online
    if b'200' in sh('shell', 'curl -sI -m 5 https://raw.githubusercontent.com/Manh2806/an-gi-day/main/app/data.json | head -1'):
        break
    time.sleep(2)
else:
    print('emulator has no network')
t = time.time(); launch()
ok['list'] = bool(wait('quán, cập nhật', 60)); print('first list after', round(time.time() - t), 's')
shot('0-first'); print('old page shown:', bool(find('BAN CU')), 'downloaded', ui_build())
ok['update offered'] = tap('phiên bản mới'); time.sleep(4)
ok['update applied'] = bool(wait('quán, cập nhật')) and not find('BAN CU'); print('downloaded ui-build', ui_build()); shot('1-updated')
launch(); ok['kept after restart'] = bool(wait('quán, cập nhật')); time.sleep(4)
ok['kept after restart'] &= not find('BAN CU'); shot('1b-restarted')
ok['photo'] = tap('Ảnh món'); time.sleep(7); shot('2-photo'); tap('Đóng')
def front():
    return re.search(r'mCurrentFocus=.*', sh('shell', 'dumpsys', 'window').decode('utf-8', 'replace')).group(0)
tap('Sao, đánh giá'); time.sleep(8); print(front()); shot('3-maps')
ok['maps app opens'] = 'com.google.android.apps.maps' in front()
for _ in range(4):
    if 'vn.angiday' in front():
        break
    sh('shell', 'input', 'keyevent', 'BACK'); time.sleep(2)
ok['back returns'] = 'vn.angiday' in front()
sh('shell', 'wm', 'size', '1840x2000'); sh('shell', 'wm', 'density', '360'); time.sleep(5)
tap('Ảnh món'); time.sleep(6); shot('6-unfolded-photo')
tap('Đóng'); ok['random'] = tap('Chọn ngẫu nhiên'); time.sleep(5); shot('7-random')
ok['one drawn'] = dump().count('Ảnh món') == 1
open('shots/logcat.txt', 'wb').write(sh('logcat', '-d', '-b', 'all', '-t', '40000'))
crash = sh('logcat', '-d', '-b', 'crash').decode('utf-8', 'replace')
ok['no crash'] = 'vn.angiday' not in crash
print(crash[-2500:] if not ok['no crash'] else '')
for k, v in ok.items():
    print('PASS' if v else 'FAIL', k)
raise SystemExit(not all(ok.values()))
