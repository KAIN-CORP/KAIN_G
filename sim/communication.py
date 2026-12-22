"""Emergent communication: discrete signals reinforced by outcome correlation."""
import random
import json
from collections import defaultdict, Counter

SIGNALS = list(range(10))  # discrete signal ids

class SignalChannel:
    def __init__(self):
        self.log = []  # list of {tick, emitter, signal, context, receivers}
        self.meanings = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))  # creature_id -> signal -> context -> score

    def emit(self, creature, signal, context, tick):
        self.log.append({"tick": tick, "emitter": creature.id, "signal": signal, "context": context})
        # receivers in range learn
        return signal

    def observe(self, receiver, signal, context_outcome, tick):
        # context_outcome: what happened after signal (e.g. "food", "danger")
        self.meanings[receiver.id][signal][context_outcome] += 1.0

    def infer_meaning(self, creature_id, signal):
        m = self.meanings.get(creature_id, {}).get(signal, {})
        if not m:
            return None
        return max(m.items(), key=lambda kv: kv[1])[0]

    def stabilize_log(self, path):
        import json as _j
        with open(path, "w") as f:
            json.dump({"log": self.log[-500:], "meanings": {k: dict(v) for k,v in self.meanings.items()}}, f, indent=2, default=str)

    def inherit_vocabulary(self, parent, child, rng=None):
        rng = rng or random.Random()
        # child inherits parent's top signal meanings with mutation
        pm = self.meanings.get(parent.id, {})
        for sig, ctxs in pm.items():
            if ctxs:
                top = max(ctxs.items(), key=lambda kv: kv[1])[0]
                if rng.random() < 0.8:
                    self.meanings[child.id][sig][top] = self.meanings[child.id][sig].get(top,0)+1.0
        # mutation: new signal
        if rng.random() < 0.1:
            ns = rng.choice(SIGNALS)
            self.meanings[child.id][ns]["novel"] = 1.0