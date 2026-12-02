"""Fixed-step explicit integrators. No step mutates its input state."""


def rk4_step(rhs, t, y, h, *args):
    """Classical fourth order step, including any work/loss components."""
    k1 = rhs(t, y, *args)
    k2 = rhs(t + h/2, y + (h/2)*k1, *args)
    k3 = rhs(t + h/2, y + (h/2)*k2, *args)
    k4 = rhs(t + h, y + h*k3, *args)
    return y + (h/6)*(k1 + 2*k2 + 2*k3 + k4)


def euler_step(rhs, t, y, h, *args):
    return y + h*rhs(t, y, *args)


def euler_cromer_step(rhs, t, y, h, *args):
    """Old-time acceleration and powers; drift using the updated velocity."""
    n = (len(y) - 2) // 2
    derivative = rhs(t, y, *args)
    result = y.copy()
    result[n:] = y[n:] + h*derivative[n:]
    result[:n] = y[:n] + h*result[n:2*n]
    return result
