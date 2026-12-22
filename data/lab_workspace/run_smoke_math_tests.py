"""Generated scientific utility for: Build me a math utility"""
import math

def summarize_series(values):
    if not values:
        return {'count': 0, 'mean': 0.0, 'std': 0.0}
    n = len(values)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / n
    return {'count': n, 'mean': round(mean, 4), 'std': round(math.sqrt(var), 4)}

def is_prime(n):
    if n < 2:
        return False
    for d in range(2, int(math.isqrt(n)) + 1):
        if n % d == 0:
            return False
    return True

def solve_linear_system_2x2(a1, b1, c1, a2, b2, c2):
    det = a1 * b2 - a2 * b1
    if abs(det) < 1e-12:
        raise ValueError('Singular 2x2 matrix')
    return ((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det)



res = summarize_series([2, 4, 4, 4, 5, 5, 7, 9])
assert res['count'] == 8 and res['mean'] == 5.0 and res['std'] == 2.0
assert is_prime(59) and not is_prime(57)
x, y = solve_linear_system_2x2(2, 1, 5, 1, -1, 1)
assert abs(x - 2.0) < 1e-9 and abs(y - 1.0) < 1e-9
print('ALL_TESTS_PASSED', res)
