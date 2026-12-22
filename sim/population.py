"""Population management: reproduction, evolution, tiers."""
import random
import uuid
from .creature import Creature
from .config import TIER1_CAP, TIER2_CAP, HUMAN_REPRO_PROB, ANIMAL_REPRO_PROB

def initial_population(world, n_humans=2, n_animals=None):
    creatures = []
    rng = random.Random(42)
    # humans Adam & Eve
    # place near center on land
    cx, cy = world.width//2, world.height//2
    # find land
    while world.tile(cx,cy).biome in ("ocean","mountain"):
        cx = rng.randrange(world.width); cy = rng.randrange(world.height)
    adam = Creature(species="human", tier="voice", x=cx, y=cy, sex="M", rng=random.Random(1))
    adam.id = "adam"
    eve = Creature(species="human", tier="voice", x=cx+1, y=cy, sex="F", rng=random.Random(2))
    eve.id = "eve"
    creatures += [adam, eve]
    # animals: gradient
    if n_animals is None:
        n_animals = 40
    species_list = [("deer", "instinct"), ("wolf", "instinct"), ("rabbit", "instinct"),
                    ("fox", "net"), ("bear", "net"), ("elephant", "net")]
    for i in range(n_animals):
        sp, tier = random.choice(species_list)
        x = rng.randrange(world.width); y = rng.randrange(world.height)
        while world.tile(x,y).biome in ("ocean",):
            x = rng.randrange(world.width); y = rng.randrange(world.height)
        c = Creature(species=sp, tier=tier, x=x, y=y, rng=random.Random(100+i))
        creatures.append(c)
    return creatures

def step_reproduction(creatures, world, sim_tick, rng=None):
    rng = rng or random.Random()
    new_children = []
    # group by proximity
    by_pos = {}
    for c in creatures:
        if not c.alive: continue
        by_pos.setdefault((c.x,c.y), []).append(c)
    # also nearby within radius 2
    alive = [c for c in creatures if c.alive]
    pairs_tried = set()
    for i,a in enumerate(alive):
        if not a.can_reproduce(sim_tick): continue
        # find mate nearby
        for b in alive:
            if b is a or not b.can_reproduce(sim_tick): continue
            if a.species != b.species: continue
            if a.sex == b.sex: continue
            dist = max(abs(a.x-b.x), abs(a.y-b.y))
            if a.species == "human":
                if dist > 6: continue
            else:
                if dist > 2: continue
            key = tuple(sorted([a.id,b.id]))
            if key in pairs_tried: continue
            pairs_tried.add(key)
            # resource gate: need food nearby
            t = world.tile(a.x,a.y)
            if t.resources.get("food",0) < 0.2: continue
            # probability
            if a.species == "human":
                prob = HUMAN_REPRO_PROB
            else:
                prob = ANIMAL_REPRO_PROB
            if rng.random() < prob:
                child = a.mate_with(b, world, sim_tick, rng=rng)
                # tier assignment for humans
                if child.species == "human":
                    child.tier = assign_tier(child, creatures, sim_tick)
                # place child near parents
                child.x = a.x; child.y = a.y
                # attach memory later by sim
                new_children.append(child)
                # cost resources
                t.resources["food"] = max(0, t.resources["food"]-1.0)
                a.needs.energy = max(0, a.needs.energy-0.1)
                b.needs.energy = max(0, b.needs.energy-0.1)
                a.last_birth_tick = sim_tick
                b.last_birth_tick = sim_tick
    return new_children

def assign_tier(child, creatures, sim_tick):
    # Tier1 is a hard cap: a human is voiced only while a voice slot is free.
    # Everyone else is a net-tier human; promotion happens through notable events.
    voices = [c for c in creatures if c.alive and c.species=="human" and c.tier=="voice"]
    if child.generation <= 2 and len(voices) < TIER1_CAP:
        return "voice"
    return "net"

def promote_demote(creatures, sim_tick, notable_events):
    # notable_events: set of creature ids involved in discoveries/deaths etc.
    for c in creatures:
        if c.species != "human" or not c.alive: continue
        if c.id in notable_events and c.tier == "net":
            # promote to voice if under cap
            voices = [x for x in creatures if x.species=="human" and x.tier=="voice" and x.alive]
            if len(voices) < 20:
                c.tier = "voice"
                if c.net is None:
                    from .neural import NeuralNet
                    c.net = NeuralNet(rng=c.rng)
        # demote if too many voices? keep cap
    voices = [x for x in creatures if x.species=="human" and x.tier=="voice" and x.alive]
    if len(voices) > 20:
        # demote oldest non-adam
        voices_sorted = sorted([v for v in voices if v.id not in ("adam","eve")], key=lambda c: c.needs.age)
        for v in voices_sorted[:len(voices)-20]:
            v.tier = "net"

def genetic_drift_log(creatures):
    humans = [c for c in creatures if c.species=="human" and c.alive]
    gens = {}
    for c in humans:
        gens[c.generation] = gens.get(c.generation,0)+1
    return gens