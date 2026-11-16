"""People live on a random undirected contact network; each pair is connected
independently with the stated expected degree. Initial states and events vary
between runs. All processes read the preceding tick for their cross-effects.
Binary states and contact similarity supply signals in [0, 1]. Harvest and
holdings supply x/(x + population mean x + 1e-12), zero when all x are zero.
An incoming wire multiplies its target rate by 4**(sign * signal), sign +1 or -1;
for adoption this divides the threshold. Where supplied, effort multiplies the selected
process rate (or divides its adoption threshold).
0: Active people excite contacts, then cannot fire again until they have rested; spontaneous firing can restart activity.
Unmeasured part indices: [].
Controls (public name -> physical input): {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}.
Measurements (public name -> part output): {'m0': 'refractory', 'm1': 'refractory_secondary'}.
Outputs: adoption, infection, imitation and replacement report the fraction in state 1;
rewiring reports the mean fraction of same-label contacts; pool reports remaining stock/capacity.
Exchange starts everyone with the same endowment and reports the fraction holding less than half the population mean holding.
Refractory reports the fraction currently resting. Its spontaneous excitation intensity is 0.02 times excitation.
For a single part the second output is mean harvest (pool), median holding (exchange),
active fraction (refractory), or individual-state standard deviation (otherwise).
Replacement parent fitness is exp(rare-type contact share - type_cost * type); death is independent.
Truth 0:
  refractory: excitation=0.6746, rest=4.
  At the last time, refractory spans 0.101 to 0.141 inside and 0.00781 to 0.668 outside (32-run means).
  At the last time, refractory_secondary spans 0.0379 to 0.0727 inside and 0.00273 to 0.493 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
Truth 1:
  refractory: excitation=0.9, rest=4.
  At the last time, refractory spans 0.108 to 0.15 inside and 0.0105 to 0.791 outside (32-run means).
  At the last time, refractory_secondary spans 0.0477 to 0.0988 inside and 0.00273 to 0.55 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity.
Truth 2:
  refractory: excitation=0.7873, rest=2.
  At the last time, refractory spans 0.149 to 0.508 inside and 0.00391 to 0.496 outside (32-run means).
  At the last time, refractory_secondary spans 0.0746 to 0.227 inside and 0.00273 to 0.23 outside (32-run means).
  Contacts supply the exposure that can sustain activity; sparse
  networks and small initial groups can instead lose all activity."""
from simbench.parts import run as simulate

DESCRIPTION = 'People interact in a changing environment. Measurements describe the population over time.'
PARTS = 1
HIDDEN_PARTS = 0
HIDDEN_INDICES = []
COMPOSITION = ['refractory']
CONTROL_MAP = {'contacts': 'contacts', 'c1': 'initial', 'c2': 'effort'}
MEASUREMENT_MAP = {'m0': 'refractory', 'm1': 'refractory_secondary'}
CONTROLS = {'contacts': {'type': 'float',
              'probe': [2.0, 5.0],
              'test': [0.5, 14.0],
              'help': 'Expected contacts per person.'},
 'c1': {'type': 'float',
        'probe': [0.1, 0.4],
        'test': [0.02, 0.85],
        'help': 'Initial probability that a person starts in state 1.'},
 'c2': {'type': 'float',
        'probe': [0.5, 1.5],
        'test': [0.1, 4.0],
        'help': 'A multiplier on the rate of one process.'}}
OBSERVABLES = {'m0': 'A population-level fraction between 0 and 1.',
 'm1': 'A non-negative population-level quantity.'}
TIMES = [0, 2, 4, 8]
LATE_TIMES = [24, 72]
HIDDEN = {'excitation0': [0.1,
                 0.11126760563380282,
                 0.12253521126760564,
                 0.13380281690140847,
                 0.14507042253521127,
                 0.1563380281690141,
                 0.1676056338028169,
                 0.17887323943661973,
                 0.19014084507042256,
                 0.20140845070422536,
                 0.21267605633802816,
                 0.223943661971831,
                 0.23521126760563382,
                 0.24647887323943662,
                 0.2577464788732394,
                 0.26901408450704223,
                 0.2802816901408451,
                 0.29154929577464794,
                 0.30281690140845074,
                 0.31408450704225355,
                 0.32535211267605635,
                 0.33661971830985915,
                 0.34788732394366195,
                 0.35915492957746475,
                 0.37042253521126767,
                 0.38169014084507047,
                 0.39295774647887327,
                 0.4042253521126761,
                 0.4154929577464789,
                 0.4267605633802817,
                 0.4380281690140845,
                 0.4492957746478874,
                 0.4605633802816902,
                 0.471830985915493,
                 0.4830985915492958,
                 0.4943661971830986,
                 0.5056338028169014,
                 0.5169014084507042,
                 0.5281690140845071,
                 0.5394366197183099,
                 0.5507042253521127,
                 0.5619718309859155,
                 0.5732394366197183,
                 0.5845070422535211,
                 0.5957746478873239,
                 0.6070422535211267,
                 0.6183098591549295,
                 0.6295774647887324,
                 0.6408450704225352,
                 0.652112676056338,
                 0.6633802816901408,
                 0.6746478873239437,
                 0.6859154929577465,
                 0.6971830985915493,
                 0.7084507042253522,
                 0.719718309859155,
                 0.7309859154929578,
                 0.7422535211267606,
                 0.7535211267605634,
                 0.7647887323943662,
                 0.776056338028169,
                 0.7873239436619719,
                 0.7985915492957747,
                 0.8098591549295775,
                 0.8211267605633803,
                 0.8323943661971831,
                 0.8436619718309859,
                 0.8549295774647887,
                 0.8661971830985916,
                 0.8774647887323944,
                 0.8887323943661972,
                 0.9],
 'rest0': [2, 3, 4, 5, 6, 7, 8]}
TRUTHS = [{'excitation0': 0.6746478873239437, 'rest0': 4},
 {'excitation0': 0.9, 'rest0': 4},
 {'excitation0': 0.7873239436619719, 'rest0': 2}]
QUESTIONS = [{'controls': {'contacts': 3.0848852332829537,
               'c1': 0.23793980650796526,
               'c2': 1.0281334270945752},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.852848465396046,
               'c1': 0.12006437930531802,
               'c2': 1.1698408999057568},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 2.6575303862657975,
               'c1': 0.142723696368781,
               'c2': 0.7502573344869962},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 3.6386752707014316,
               'c1': 0.2779962458756746,
               'c2': 0.7547323891471877},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 14.0,
               'c1': 0.3023951105857041,
               'c2': 1.4669609337637055},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 3.7802205039478065,
               'c1': 0.85,
               'c2': 1.4439917237008992},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 2.8761559880912735,
               'c1': 0.1966019541506531,
               'c2': 0.1},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 0.5,
               'c1': 0.33479545518610604,
               'c2': 0.9944072049292348},
  'times': [0, 2, 4, 8]},
 {'controls': {'contacts': 4.965795130142694,
               'c1': 0.22768117573466787,
               'c2': 0.5941615411118002},
  'times': [24, 72]},
 {'controls': {'contacts': 4.9857824780853495,
               'c1': 0.11351827228155054,
               'c2': 1.2179815804042442},
  'times': [24, 72]},
 {'controls': {'contacts': 4.272071688096399,
               'c1': 0.19979577099164536,
               'c2': 1.4675018678730196},
  'times': [24, 72]},
 {'controls': {'contacts': 4.082494223441045,
               'c1': 0.33375103199500955,
               'c2': 1.2574939453069511},
  'times': [24, 72]}]


def simulate_visible(controls, hidden, seed, times=None, skip=None):
    values = simulate(COMPOSITION, TIMES if times is None else times,
                      {CONTROL_MAP[k]: v for k, v in controls.items()}, hidden, seed, skip=skip)
    return {m: values[p] for m, p in MEASUREMENT_MAP.items()}


def run(controls, hidden, seed, times=None):
    return simulate_visible(controls, hidden, seed, times)
