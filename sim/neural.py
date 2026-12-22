"""Small evolving neural network (genetic)."""
import random
import math
import json
from .config import NET_INPUTS, NET_HIDDEN, NET_OUTPUTS, ACTIONS

class NeuralNet:
    def __init__(self, weights=None, rng=None):
        self.rng = rng or random.Random()
        n_in = NET_INPUTS
        n_h = NET_HIDDEN
        n_out = NET_OUTPUTS
        # weights: input->hidden (n_in*n_h), hidden bias (n_h), hidden->output (n_h*n_out), output bias (n_out)
        total = n_in*n_h + n_h + n_h*n_out + n_out
        if weights is None:
            self.weights = [self.rng.uniform(-1,1) for _ in range(total)]
        else:
            self.weights = list(weights)
        self.fitness = 0.0

    def _split(self):
        n_in, n_h, n_out = NET_INPUTS, NET_HIDDEN, NET_OUTPUTS
        i = 0
        W1 = self.weights[i:i+n_in*n_h]; i+=n_in*n_h
        b1 = self.weights[i:i+n_h]; i+=n_h
        W2 = self.weights[i:i+n_h*n_out]; i+=n_h*n_out
        b2 = self.weights[i:i+n_out]; i+=n_out
        return W1,b1,W2,b2

    def forward(self, inputs):
        W1,b1,W2,b2 = self._split()
        n_in,n_h,n_out = NET_INPUTS, NET_HIDDEN, NET_OUTPUTS
        # pad/truncate inputs
        x = list(inputs) + [0.0]*(NET_INPUTS-len(inputs))
        x = x[:NET_INPUTS]
        h = []
        for j in range(n_h):
            s = b1[j]
            for i in range(n_in):
                s += W1[j*n_in + i]*x[i] if False else W1[i*n_h + j]*x[i]
            h.append(math.tanh(s))
        out = []
        for k in range(n_out):
            s = b2[k]
            for j in range(n_h):
                s += W2[j*n_out + k]*h[j]
            out.append(s)
        # softmax
        mx = max(out)
        exps = [math.exp(o-mx) for o in out]
        tot = sum(exps)
        probs = [e/tot for e in exps]
        return probs

    def choose_action(self, inputs):
        probs = self.forward(inputs)
        # sample
        r = self.rng.random()
        acc = 0.0
        for idx,p in enumerate(probs):
            acc += p
            if r <= acc:
                return ACTIONS[idx], probs
        return ACTIONS[-1], probs

    def to_dict(self):
        return {"weights": self.weights, "fitness": self.fitness}

    @classmethod
    def from_dict(cls, d, rng=None):
        net = cls(weights=d.get("weights"), rng=rng)
        net.fitness = d.get("fitness",0.0)
        return net

def crossover(a: NeuralNet, b: NeuralNet, rng=None):
    rng = rng or random.Random()
    wa, wb = a.weights, b.weights
    n = len(wa)
    point = rng.randrange(n)
    child = wa[:point] + wb[point:]
    return NeuralNet(weights=child, rng=rng)

def mutate(net: NeuralNet, rate=0.1, scale=0.3, rng=None):
    rng = rng or random.Random()
    w = list(net.weights)
    for i in range(len(w)):
        if rng.random() < rate:
            w[i] += rng.gauss(0, scale)
    net.weights = w
    return net

def breed(parents, rng=None):
    rng = rng or random.Random()
    if len(parents) < 2:
        p = parents[0]
        child = NeuralNet(weights=list(p.weights), rng=rng)
        mutate(child, rng=rng)
        return child
    a,b = rng.sample(parents, 2)
    child = crossover(a,b,rng=rng)
    mutate(child, rng=rng)
    return child