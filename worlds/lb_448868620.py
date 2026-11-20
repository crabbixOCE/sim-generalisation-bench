"""Private. Minimum-wage economy, labour family. Truth: {"eps": 8.38, "eta": 2.094, "rho": 0.075, "alpha": 0.66, "tau": 3.437, "d": 0.121, "pass_": 0.048}"""
from simbench import labour as _labour

FAMILY = 'labour'
SEED = 448868620
TRUTHS = [{"eps": 8.38, "eta": 2.094, "rho": 0.075, "alpha": 0.66, "tau": 3.437, "d": 0.121, "pass_": 0.048}]
QUESTIONS, EXAMPLES = _labour.make_questions(_labour.economy(SEED)['question_rng'])
BANK = _labour.bank_pilots(SEED)
CURRENT_WAGE = _labour.current_wage(SEED, TRUTHS[0])
