def solve(values, threshold):
    out = []
    running = 0.0
    for i, v in enumerate(values):
        if i > 0 and (v - (running / i)) > threshold:
            out.append(i)
        running += v
    return out

assert solve([10, 10, 10, 20, 11], 5) == [3]
assert solve([1, 2, 3, 10], 4) == [3]
assert solve([], 1) == []
print('VERIFIED_OK')
