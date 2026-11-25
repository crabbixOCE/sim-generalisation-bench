"""Level 3: testing and tracing adherence erodes during the rollout."""
from .. import health

FAMILY = health.FAMILY
CONDITION = 'horizon'
TRUTHS = [{
    'name': CONDITION,
    'testing_fatigue_day': 70,
    # Mass clinics open first. The home vaccination programme takes longer to staff.
    'vaccine_delivery_delays': {'vax_youth': 12, 'vax_adults': 12, 'vax_elderly': 80},
    'report_severe_trajectory': True,
    'privileged_start': (0., 1., 0., 0., 0., 1.),
}]
