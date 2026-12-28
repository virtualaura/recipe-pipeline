"""Run one command, watch memory and disk, and stop the command when either runs low.

Every 10 seconds: memory still available (kern.memorystatus_level, percent), growth of swap since the start, free disk.
When a limit is passed twice in a row, only the process group started here is stopped. A row goes to LOG.csv every
10 seconds; a line is printed every minute.

Usage: venv/bin/python tools/guarded_run.py LOG.csv [--min-memory 12] [--max-swap-gb 12] [--min-disk-gb 25] -- COMMAND ...
Exit: the command's own code; 75 when it was stopped here.
"""
import argparse, csv, os, re, shutil, signal, subprocess, sys, time


def sysctl(name):
    return subprocess.run(['/usr/sbin/sysctl', '-n', name], capture_output=True, text=True).stdout


def state():
    swap = re.search(r'used = ([\d.]+)M', sysctl('vm.swapusage'))
    return int(sysctl('kern.memorystatus_level') or 100), float(swap[1]) / 1024 if swap else 0.0, shutil.disk_usage('.').free / 1e9


def main():
    a = argparse.ArgumentParser(); a.add_argument('log')
    a.add_argument('--min-memory', type=float, default=12); a.add_argument('--max-swap-gb', type=float, default=12)
    a.add_argument('--min-disk-gb', type=float, default=25); a.add_argument('--every', type=float, default=10)
    i = sys.argv.index('--'); cmd = sys.argv[i + 1:]; a = a.parse_args(sys.argv[1:i])
    t0, swap0 = time.time(), state()[1]
    p = subprocess.Popen(cmd, start_new_session=True)
    over, n, low_mem, max_swap, low_disk = 0, 0, 100, 0.0, 1e9
    with open(a.log, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(('seconds', 'memory available %', 'swap growth GB', 'free disk GB'))
        while True:
            try: p.wait(a.every); break
            except subprocess.TimeoutExpired: pass
            m, s, d = state(); s -= swap0; n += 1
            low_mem, max_swap, low_disk = min(low_mem, m), max(max_swap, s), min(low_disk, d)
            w.writerow((round(time.time() - t0), m, round(s, 1), round(d, 1))); f.flush()
            if n % 6 == 0: print(f'guard {time.time() - t0:.0f} s: memory available {m}%, swap growth {s:.1f} GB, free disk {d:.0f} GB', flush=True)
            over = over + 1 if m < a.min_memory or s > a.max_swap_gb or d < a.min_disk_gb else 0
            if over == 2:
                print(f'guard: STOPPED, memory {m}%, swap growth {s:.1f} GB, free disk {d:.0f} GB', flush=True)
                os.killpg(p.pid, signal.SIGTERM)
                try: p.wait(20)
                except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait()
                return 75
    print(f'guard: exit {p.returncode} after {time.time() - t0:.0f} s; lowest memory {low_mem}%, most swap growth {max_swap:.1f} GB, lowest disk {low_disk:.0f} GB', flush=True)
    return p.returncode


if __name__ == '__main__':
    sys.exit(main())
