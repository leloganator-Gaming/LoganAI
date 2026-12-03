from loganai.synthesis_evaluation import lexical_scores, rouge_l_f1, unsupported_numbers


def test_rouge_l_rewards_shared_ordered_content():
    assert rouge_l_f1("les plaques bougent lentement", "les plaques bougent") > 0.7


def test_rouge_l_is_zero_for_empty_candidate():
    assert rouge_l_f1("un texte de référence", "") == 0.0


def test_lexical_scores_are_bounded():
    scores = lexical_scores("le vent produit de l'énergie", "le vent produit")
    assert all(0.0 <= value <= 1.0 for value in scores.values())
    assert scores["token_precision"] == 1.0
    assert 0.0 < scores["token_recall"] < 1.0


def test_unsupported_numbers_are_flagged():
    assert unsupported_numbers("La durée est de 12 jours.", "La durée est de 12 jours, soit 30 ans.") == ["30"]


def test_numbers_present_in_source_are_not_flagged():
    assert unsupported_numbers("Le taux est de 3,5 %.", "Le taux est de 3,5 %.") == []
