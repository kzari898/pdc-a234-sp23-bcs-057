"""Fault-tolerance test: start 5 nodes, wait for agreement, hard-kill the leader, time re-election.
Usage: python election/test_failover.py [kills, default 1]"""
import os, subprocess, sys, time, xmlrpc.client
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from node import BASE_PORT, HOST, LOG, N_NODES, TimeoutTransport


def leader_of(i):
    try:
        return xmlrpc.client.ServerProxy(f"http://{HOST}:{BASE_PORT + i}", transport=TimeoutTransport()).get_leader()
    except OSError:
        return None


def wait_for_agreement(alive, expected, limit):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < limit:
        if all(leader_of(i) == expected for i in alive):
            return time.perf_counter() - t0
        time.sleep(0.1)
    return None


def note(text):
    line = f"{datetime.now().isoformat(timespec='milliseconds')} TEST {text}\n"
    open(LOG, "a").write(line)
    print(line, end="", flush=True)


if __name__ == "__main__":
    kills = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    if os.path.exists(LOG):
        os.remove(LOG)
    procs = {i: subprocess.Popen([sys.executable, os.path.join(HERE, "node.py"), "--id", str(i)],
                                 stdout=subprocess.DEVNULL) for i in range(N_NODES)}
    ok = True
    try:
        alive = list(procs)
        assert wait_for_agreement(alive, max(alive), 15) is not None, "initial election did not converge"
        note(f"all nodes agree: leader is node{max(alive)}")
        for _ in range(kills):
            time.sleep(3)  # let a few heartbeats flow
            dead = max(alive)
            procs[dead].kill()  # hard kill, like kill -9 / TerminateProcess
            alive.remove(dead)
            note(f"KILLED leader node{dead}")
            took = wait_for_agreement(alive, max(alive), 10)
            if took is None:
                ok = False
                note(f"FAIL: no agreement on node{max(alive)} within 10 s")
                break
            note(f"RECOVERED: all of {['node%d' % i for i in alive]} agree on leader node{max(alive)} "
                 f"{took:.2f} s after the kill")
    finally:
        for p in procs.values():
            p.kill()
    sys.exit(0 if ok else 1)
