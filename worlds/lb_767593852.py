"""Private. Minimum-wage economy, labour family. Truth: {"eps": 2.915, "eta": 1.715, "rho": 0.254, "alpha": 1.307, "tau": 4.168, "d": 0.179, "pass_": 0.03}"""
from simbench import labour as _labour

FAMILY = 'labour'
SEED = 767593852
TRUTHS = [{"eps": 2.915, "eta": 1.715, "rho": 0.254, "alpha": 1.307, "tau": 4.168, "d": 0.179, "pass_": 0.03}]
QUESTIONS, EXAMPLES = _labour.make_questions(_labour.economy(SEED)['question_rng'])
BANK = _labour.bank_pilots(SEED)
CURRENT_WAGE = _labour.current_wage(SEED, TRUTHS[0])
