import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from sim.world import World
from sim.creature import Creature
from sim.population import initial_population

def main():
    w = World(seed=1)
    assert w.width == 64
    biomes = set(w.tile(x,y).biome for y in range(w.height) for x in range(w.width))
    assert "ocean" in biomes and "plains" in biomes
    creatures = initial_population(w)
    assert any(c.species=="human" and c.tier=="voice" for c in creatures)
    assert any(c.tier=="instinct" for c in creatures)
    assert any(c.tier=="net" for c in creatures)
    print("PHASE0 OK: biomes", len(biomes), "creatures", len(creatures))

if __name__ == "__main__":
    main()