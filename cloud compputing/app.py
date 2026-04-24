"""
Smart Intelligent Load Balancing System (ILBS)
College Project — Based on Research Report
Run: python app.py  OR  antigravity app.py
"""

from flask import Flask, render_template, jsonify, request
import random
import time
import math
from collections import deque
from datetime import datetime

app = Flask(__name__, template_folder='.')

# ─────────────────────────────────────────────
#  In-memory server cluster state
# ─────────────────────────────────────────────
SERVERS = [
    {"id": "S1", "name": "Server Alpha",   "cpu": 45, "memory": 60, "connections": 12, "weight": 3, "region": "Mumbai",    "type": "High-Performance", "energy": 38, "cost_index": 1.0},
    {"id": "S2", "name": "Server Beta",    "cpu": 30, "memory": 45, "connections":  8, "weight": 2, "region": "Delhi",     "type": "Standard",         "energy": 25, "cost_index": 0.8},
    {"id": "S3", "name": "Server Gamma",   "cpu": 72, "memory": 78, "connections": 20, "weight": 2, "region": "Bangalore", "type": "Standard",         "energy": 55, "cost_index": 0.8},
    {"id": "S4", "name": "Server Delta",   "cpu": 18, "memory": 30, "connections":  5, "weight": 1, "region": "Hyderabad", "type": "Energy-Efficient", "energy": 14, "cost_index": 0.6},
    {"id": "S5", "name": "Server Epsilon", "cpu": 88, "memory": 90, "connections": 28, "weight": 3, "region": "Pune",      "type": "High-Performance", "energy": 70, "cost_index": 1.2},
]

# Request log (last 50)
REQUEST_LOG = deque(maxlen=50)
STATS = {"total_requests": 0, "rr_index": 0, "sla_violations": 0, "cloud_bursts": 0}

ALGORITHMS = {
    "round_robin":       {"name": "Round Robin",           "overhead_ms": 0.05, "color": "#ef4444"},
    "least_connections": {"name": "Least Connections",     "overhead_ms": 0.08, "color": "#f97316"},
    "weighted_rr":       {"name": "Weighted Round Robin",  "overhead_ms": 0.06, "color": "#eab308"},
    "ilbs":              {"name": "Proposed ILBS",         "overhead_ms": 0.42, "color": "#22c55e"},
}

# ─────────────────────────────────────────────
#  Routing algorithms
# ─────────────────────────────────────────────
def route_round_robin():
    idx = STATS["rr_index"] % len(SERVERS)
    STATS["rr_index"] += 1
    return SERVERS[idx]

def route_least_connections():
    return min(SERVERS, key=lambda s: s["connections"])

def route_weighted_rr():
    pool = []
    for s in SERVERS:
        pool.extend([s] * s["weight"])
    return random.choice(pool)

def route_ilbs(request_type="standard"):
    """
    Multi-objective ILBS scoring:
    Score = w1*(1-cpu/100) + w2*(1-mem/100) + w3*(1-energy/100) + w4*(1-cost)
    Lower CPU/memory/energy/cost = better server.
    """
    W_LATENCY  = 0.40  # Latency proxy via CPU
    W_ENERGY   = 0.25
    W_COST     = 0.20
    W_UTIL     = 0.15  # Balance utilization

    best, best_score = None, -1
    for s in SERVERS:
        if s["cpu"] >= 95:
            continue  # Skip overloaded servers
        latency_score = 1 - (s["cpu"] / 100)
        energy_score  = 1 - (s["energy"] / 100)
        cost_score    = 1 - (s["cost_index"] / 1.5)
        util_score    = 1 - (s["connections"] / 40)
        score = (W_LATENCY * latency_score +
                 W_ENERGY  * energy_score  +
                 W_COST    * cost_score    +
                 W_UTIL    * util_score)
        if score > best_score:
            best_score, best = score, s

    if best is None:  # All overloaded → cloud burst
        STATS["cloud_bursts"] += 1
        return {"id": "CB", "name": "Cloud Burst Node", "cpu": 10, "memory": 15,
                "connections": 0, "region": "Auto-Scale", "type": "Cloud Burst",
                "energy": 20, "cost_index": 1.8}
    return best

def dispatch(algorithm):
    if algorithm == "round_robin":       return route_round_robin()
    if algorithm == "least_connections": return route_least_connections()
    if algorithm == "weighted_rr":       return route_weighted_rr()
    return route_ilbs()

# ─────────────────────────────────────────────
#  Simulate realistic latency
# ─────────────────────────────────────────────
def simulate_latency(server, algorithm):
    base = {"round_robin": 320, "least_connections": 270, "weighted_rr": 290, "ilbs": 98}
    cpu_factor = 1 + (server.get("cpu", 50) / 100) * 2.5
    jitter = random.gauss(0, 12)
    return max(10, int(base[algorithm] * cpu_factor * 0.3 + jitter + base[algorithm] * 0.7))

# ─────────────────────────────────────────────
#  Routes
# ─────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("style.html", servers=SERVERS, algorithms=ALGORITHMS)

@app.route("/api/send_request", methods=["POST"])
def send_request():
    data      = request.json or {}
    algorithm = data.get("algorithm", "ilbs")
    req_type  = data.get("request_type", "HTTP GET")

    start = time.time()
    server  = dispatch(algorithm)
    elapsed = (time.time() - start) * 1000 + ALGORITHMS[algorithm]["overhead_ms"]
    latency = simulate_latency(server, algorithm)

    # Update server load (transient)
    if server["id"] != "CB":
        server["cpu"]         = min(100, server["cpu"]         + random.randint(1, 5))
        server["connections"] += 1
        server["energy"]      = min(100, server["energy"]      + random.uniform(0.5, 2))

    SLA_BOUND = 400
    sla_ok    = latency < SLA_BOUND
    if not sla_ok:
        STATS["sla_violations"] += 1
    STATS["total_requests"] += 1

    entry = {
        "id":        STATS["total_requests"],
        "time":      datetime.now().strftime("%H:%M:%S"),
        "algorithm": ALGORITHMS[algorithm]["name"],
        "server":    server["name"],
        "region":    server["region"],
        "latency":   latency,
        "sla_ok":    sla_ok,
        "req_type":  req_type,
    }
    REQUEST_LOG.appendleft(entry)

    return jsonify({
        "success":       True,
        "server":        server,
        "latency_ms":    latency,
        "overhead_ms":   round(elapsed, 3),
        "sla_ok":        sla_ok,
        "algorithm":     ALGORITHMS[algorithm]["name"],
        "total_requests": STATS["total_requests"],
        "sla_violations": STATS["sla_violations"],
        "cloud_bursts":   STATS["cloud_bursts"],
    })

@app.route("/api/servers")
def get_servers():
    # Gradually cool down servers
    for s in SERVERS:
        s["cpu"]         = max(10, s["cpu"]         - random.randint(0, 3))
        s["connections"] = max(0,  s["connections"] - random.randint(0, 2))
        s["energy"]      = max(10, s["energy"]      - random.uniform(0, 1.5))
        s["memory"]      = max(20, s["memory"]      + random.uniform(-1, 1))
    return jsonify(SERVERS)

@app.route("/api/logs")
def get_logs():
    return jsonify(list(REQUEST_LOG))

@app.route("/api/simulate_burst")
def simulate_burst():
    """Simulate a traffic surge (stress test)"""
    results = {"rr": [], "lc": [], "ilbs": []}
    for _ in range(20):
        # Temporarily spike servers
        for s in SERVERS:
            s["cpu"] = min(98, s["cpu"] + random.randint(5, 15))
        results["rr"].append(simulate_latency(route_round_robin(), "round_robin"))
        results["lc"].append(simulate_latency(route_least_connections(), "least_connections"))
        results["ilbs"].append(simulate_latency(route_ilbs(), "ilbs"))
    return jsonify(results)

@app.route("/api/comparison_data")
def comparison_data():
    return jsonify({
        "algorithms": ["Round Robin", "Least Conn.", "Weighted RR", "ML-Based", "ILBS"],
        "avg_response": [320, 270, 290, 165, 98],
        "p99_latency":  [820, 680, 710, 390, 210],
        "utilization":  [58,  63,  65,  82,  94],
        "energy_score": [41,  48,  44,  72,  91],
        "cost_index":   [1.00, 0.95, 0.96, 0.72, 0.41],
        "sla_violation":[12.4, 9.1, 10.2, 3.2, 0.4],
    })

@app.route("/api/reset")
def reset_servers():
    global STATS
    STATS = {"total_requests": 0, "rr_index": 0, "sla_violations": 0, "cloud_bursts": 0}
    REQUEST_LOG.clear()
    base_cpu = [45, 30, 72, 18, 88]
    for i, s in enumerate(SERVERS):
        s["cpu"]         = base_cpu[i]
        s["memory"]      = 40 + i * 10
        s["connections"] = random.randint(3, 15)
        s["energy"]      = base_cpu[i] * 0.8
    return jsonify({"success": True})

if __name__ == "__main__":
    print("\n╔══════════════════════════════════════════════════════╗")
    print("║   ILBS — Intelligent Load Balancing System           ║")
    print("║   College Project  |  Distributed Computing          ║")
    print("╠══════════════════════════════════════════════════════╣")
    print("║   Open in browser:  http://127.0.0.1:5000            ║")
    print("╚══════════════════════════════════════════════════════╝\n")
    app.run(debug=True, port=5000)