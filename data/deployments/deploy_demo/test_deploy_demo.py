from deploy_demo_core import *
res = summarize_series([2, 4, 4, 4, 5, 5, 7, 9])
assert res['count'] == 8 and res['mean'] == 5.0 and res['std'] == 2.0
assert is_prime(59) and not is_prime(57)
x, y = solve_linear_system_2x2(2, 1, 5, 1, -1, 1)
assert abs(x - 2.0) < 1e-9 and abs(y - 1.0) < 1e-9
print('ALL_TESTS_PASSED', res)
