"""Private. Minimum-wage economy, labour family. Truth: {"eps": 10.972, "eta": 2.372, "rho": 0.113, "alpha": 0.45, "tau": 7.241, "d": 0.002, "pass_": 0.411}"""
from simbench import labour as _labour

FAMILY = 'labour'
SEED = 950414460
TRUTHS = [{"eps": 10.972, "eta": 2.372, "rho": 0.113, "alpha": 0.45, "tau": 7.241, "d": 0.002, "pass_": 0.411}]
QUESTIONS, EXAMPLES = _labour.make_questions(_labour.economy(SEED)['question_rng'])
BANK = _labour.bank_pilots(SEED)
CURRENT_WAGE = _labour.current_wage(SEED, TRUTHS[0])
