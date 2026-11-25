"""Level 2: acute and critical care demand can exceed local bed capacity."""
from .. import health

FAMILY = health.FAMILY
CONDITION = 'cliff'
TRUTHS = [{
    'name': CONDITION,
    # Lab turnaround worsens under added testing and the tracing team has a fixed caseload.
    'testing_surge_delay': 11,
    'tracing_capacity': 3,
    'privileged_start': (0., 1., 1., 0., 0., 0.),
    'sim_pars': {
        'n_beds_hosp': 64,
        'n_beds_icu': 13,
        'no_hosp_factor': 1.3,
        'no_icu_factor': 1.4,
        'beta_layer': {'h': 2.3, 's': 0.55, 'w': 0.975, 'c': 0.14},
    },
}]
