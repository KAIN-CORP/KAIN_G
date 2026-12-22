import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from sim.sim import Simulation

def run(ticks=120, seed=1):
    s = Simulation(ticks=ticks, seed=seed)
    logs = s.run(n_ticks=ticks, verbose=False)
    return s, logs