"""Part II - Bully leader election over XML-RPC.
Usage: python election/node.py --id <0-4>   (listens on port 9000+id; peers are ids 0..4 on localhost)"""
import argparse, os, socket, threading, time, xmlrpc.client
from datetime import datetime
from socketserver import ThreadingMixIn
from xmlrpc.server import SimpleXMLRPCServer

N_NODES, BASE_PORT, HOST = 5, 9000, "127.0.0.1"
HEARTBEAT_EVERY, MISSES_ALLOWED = 1.0, 3
RPC_TIMEOUT = 0.5            # a dead peer = no answer within this
COORDINATOR_WAIT = 3.0       # after an OK, how long to wait for the winner's COORDINATOR
LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "election_log.txt")


class TimeoutTransport(xmlrpc.client.Transport):
    def make_connection(self, host):
        conn = super().make_connection(host)
        conn.timeout = RPC_TIMEOUT
        return conn


class Server(ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True


class Node:
    def __init__(self, nid):
        self.id = nid
        self.leader = None
        self.lock = threading.Lock()
        self.electing = False
        self.got_coordinator = threading.Event()

    # ---- logging: one line per message sent or received ----
    def log(self, text):
        line = f"{datetime.now().isoformat(timespec='milliseconds')} node{self.id} {text}\n"
        with open(LOG, "a") as f:
            f.write(line)
        print(line, end="", flush=True)

    def call(self, peer, method, *args):
        """RPC to a peer; returns its answer, or None if it is unreachable."""
        proxy = xmlrpc.client.ServerProxy(f"http://{HOST}:{BASE_PORT + peer}", transport=TimeoutTransport())
        try:
            return getattr(proxy, method)(*args)
        except (OSError, socket.timeout, xmlrpc.client.Error):
            return None

    # ---- RPC handlers ----
    def rpc_election(self, sender):
        self.log(f"RECV ELECTION from node{sender}")
        self.log(f"SENT OK to node{sender}")
        threading.Thread(target=self.start_election, daemon=True).start()  # a higher node takes over
        return "OK"

    def rpc_coordinator(self, leader):
        self.log(f"RECV COORDINATOR from node{leader} -> leader is node{leader}")
        with self.lock:
            self.leader = leader
        self.got_coordinator.set()
        return True

    def rpc_heartbeat(self, sender):
        return self.leader == self.id  # only "alive and still leader" counts as a good heartbeat

    def rpc_get_leader(self):
        return -1 if self.leader is None else self.leader

    # ---- the Bully algorithm ----
    def start_election(self):
        with self.lock:
            if self.electing:
                return
            self.electing = True
            self.leader = None
            self.got_coordinator.clear()
        try:
            higher = range(self.id + 1, N_NODES)
            answered = False
            for peer in higher:
                self.log(f"SENT ELECTION to node{peer}")
                if self.call(peer, "election", self.id) == "OK":
                    self.log(f"RECV OK from node{peer}")
                    answered = True
            if not answered:
                self.become_leader()
                return
            # someone higher took over: wait for its COORDINATOR, otherwise retry
            if not self.got_coordinator.wait(COORDINATOR_WAIT):
                self.log("no COORDINATOR received in time, restarting election")
                with self.lock:
                    self.electing = False
                self.start_election()
                return
        finally:
            with self.lock:
                self.electing = False

    def become_leader(self):
        with self.lock:
            self.leader = self.id
        self.log(f"ELECTED: node{self.id} is the new leader")
        for peer in range(N_NODES):
            if peer != self.id:
                self.log(f"SENT COORDINATOR to node{peer}")
                self.call(peer, "coordinator", self.id)

    def heartbeat_loop(self):
        misses = 0
        while True:
            time.sleep(HEARTBEAT_EVERY)
            leader = self.leader
            if leader is None or leader == self.id or self.electing:
                misses = 0
                continue
            if self.call(leader, "heartbeat", self.id):
                misses = 0
                continue
            misses += 1
            self.log(f"missed heartbeat {misses}/{MISSES_ALLOWED} from leader node{leader}")
            if misses >= MISSES_ALLOWED:
                self.log(f"FAILURE DETECTED: leader node{leader} unreachable, starting election")
                misses = 0
                threading.Thread(target=self.start_election, daemon=True).start()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, required=True, choices=range(N_NODES))
    nid = ap.parse_args().id
    node = Node(nid)
    server = Server((HOST, BASE_PORT + nid), logRequests=False, allow_none=True)
    for name in ("election", "coordinator", "heartbeat", "get_leader"):
        server.register_function(getattr(node, f"rpc_{name}"), name)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    node.log(f"STARTED on port {BASE_PORT + nid}")
    time.sleep(1.0)  # let peers bind their ports
    threading.Thread(target=node.start_election, daemon=True).start()
    node.heartbeat_loop()


if __name__ == "__main__":
    main()
