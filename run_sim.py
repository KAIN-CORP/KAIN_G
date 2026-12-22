"""Run the Genesis simulation. Usage: python run_sim.py [ticks] [seed]"""
import sys
from sim.sim import Simulation
ticks = int(sys.argv[1]) if len(sys.argv) > 1 else 500
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
s = Simulation(ticks=ticks, seed=seed)
logs = s.run(n_ticks=ticks, verbose=True)
print("Done. See logs/run_log.json")