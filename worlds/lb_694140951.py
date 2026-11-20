"""Private. Minimum-wage economy, labour family. Truth: {"eps": 5.23, "eta": 0.621, "rho": 0.408, "alpha": 0.569, "tau": 7.872, "d": 0.177, "pass_": 0.303}"""
from simbench import labour as _labour

FAMILY = 'labour'
SEED = 694140951
TRUTHS = [{"eps": 5.23, "eta": 0.621, "rho": 0.408, "alpha": 0.569, "tau": 7.872, "d": 0.177, "pass_": 0.303}]
QUESTIONS, EXAMPLES = _labour.make_questions(_labour.economy(SEED)['question_rng'])
BANK = _labour.bank_pilots(SEED)
CURRENT_WAGE = _labour.current_wage(SEED, TRUTHS[0])
