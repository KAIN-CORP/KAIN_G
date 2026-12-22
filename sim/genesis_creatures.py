"""Phase 12: humans design and train their own creatures (sandboxed inside sim)."""
import random
from .creature import Creature
from .neural import NeuralNet, mutate, breed
from .discovery import DiscoverySystem

class CreatureDesigner:
    @staticmethod
    def design(creator, tier, species_name, world, rng=None):
        rng = rng or random.Random()
        if tier not in ("instinct","net"):
            tier = "instinct"
        c = Creature(species=species_name, tier=tier, x=creator.x, y=creator.y, rng=rng)
        c.generation = creator.generation + 1
        c.created_by = creator.id
        return c

class TrainingArena:
    """Sandboxed training loop: evolves a net creature's weights via fitness on a simple task."""
    def __init__(self):
        self.log = []

    def train(self, creature, generations=5, rng=None):
        rng = rng or random.Random()
        if creature.net is None:
            return {"ok": False, "reason": "no net"}
        best_fitness = 0.0
        for g in range(generations):
            # simple fitness: random walk survival + eat
            fitness = rng.random()  # placeholder; real fitness from sim would be accumulated
            creature.net.fitness = fitness
            if fitness > best_fitness:
                best_fitness = fitness
            mutate(creature.net, rate=0.1, rng=rng)
        self.log.append({"creature": creature.id, "best_fitness": best_fitness, "gens": generations})
        return {"ok": True, "best_fitness": best_fitness}

def can_unlock(discovery_system: DiscoverySystem):
    return discovery_system.unlock_genesis_threshold()