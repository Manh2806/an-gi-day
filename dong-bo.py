"""Run every few minutes by Task Scheduler: publish when the Excel file or the photos changed."""
import datetime
import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import export
import osm

STATE, LOG = HERE / 'dong-bo.state', HERE / 'dong-bo.log'


def signature():
    files = [export.BOOK, *sorted(p for p in export.SHOTS.iterdir() if p.is_file())]
    text = '\n'.join(f'{p.name} {p.stat().st_mtime_ns} {p.stat().st_size}' for p in files)
    return hashlib.sha1(text.encode()).hexdigest()


def git(*args):
    r = subprocess.run(['git', *args], cwd=HERE, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:
        raise RuntimeError(f'git {args[0]}: {r.stderr.strip()[-300:]}')
    return r.stdout.strip()


def log(text):
    old = LOG.read_text(encoding='utf-8').splitlines()[-199:] if LOG.exists() else []
    LOG.write_text('\n'.join([*old, f'{datetime.datetime.now():%d/%m/%Y %H:%M}  {text}']) + '\n', encoding='utf-8')


def weekly_places():
    """Refresh the OpenStreetMap list once a week; a failure is retried the next day."""
    stamp = HERE / 'osm.state'
    if stamp.exists() and datetime.datetime.now().timestamp() < float(stamp.read_text()):
        return
    wait = 1
    try:
        if git('branch', '--show-current') != 'main':
            return
        osm.refresh()
        git('add', '--', 'app/osm.json')
        if git('diff', '--cached', '--name-only', '--', 'app/osm.json'):
            git('commit', '-m', 'Cap nhat quan tu OpenStreetMap', '--', 'app/osm.json')
            git('push', 'origin', 'main')
            log('Đã cập nhật quán từ OpenStreetMap.')
        wait = 7
    except Exception as e:  # must not stop the Excel sync below
        log(f'LỖI OpenStreetMap: {e}')
    stamp.write_text(str(datetime.datetime.now().timestamp() + wait * 86400))


def main():
    weekly_places()
    now = signature()
    if STATE.exists() and STATE.read_text() == now:
        return
    if git('branch', '--show-current') != 'main':
        raise RuntimeError('repo không ở nhánh main')
    export.main()
    # only the published data, never other files that happen to be modified
    git('add', '-A', '--', 'app/data.json', 'photos')
    changed = git('diff', '--cached', '--name-only', '--', 'app/data.json', 'photos')
    if changed:
        git('commit', '-m', 'Cap nhat danh sach quan', '--', *changed.splitlines())
    if git('rev-list', '--count', 'origin/main..main', '--', 'app/data.json', 'photos') != '0':
        git('push', 'origin', 'main')
        log('Đã đưa lên app.')
    STATE.write_text(now)


if __name__ == '__main__':
    # pythonw has no console to print to
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(HERE / 'dong-bo.out', 'w', encoding='utf-8')
    try:
        main()
    except (Exception, SystemExit) as e:
        log(f'LỖI: {e}')
        raise
