"""Level 4: closures shift contacts home and testing surges delay results."""
from .. import health

FAMILY = health.FAMILY
CONDITION = 'rebound'
TRUTHS = [{
    'name': CONDITION,
    'school_household_shift': 3.3,
    'testing_surge_delay': 12,
    'tracing_capacity': 3,
    'privileged_start': (0., 1., .6, 0., 0., 0.),
    'sim_pars': {
        'beta_layer': {'h': 1.6, 's': 0.6, 'w': 1.13, 'c': 0.08},
        'iso_factor': {'h': 0.7, 's': 0.55, 'w': 0.55, 'c': 0.55},
        'quar_factor': {'h': 0.9, 's': 0.65, 'w': 0.65, 'c': 0.65},
    },
}]
