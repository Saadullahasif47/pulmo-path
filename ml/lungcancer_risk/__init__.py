"""Engine E: published lung-cancer risk models, research only (Master Plan Section 5.8).

No model is trained here. Each model is implemented from its published equations or reference
code and may produce a number only after it reproduces a reference example to 4 decimal places
(``registry``). The applicability layer runs first: never-smokers, people outside a model's
population and missing inputs get no score.
"""
