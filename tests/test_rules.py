from twenty import rules


def test_guess_matches_name_and_aliases_ignoring_case_and_spaces():
    assert rules.is_correct("bicycle", "  Bike ")
    assert rules.is_correct("moon", "The Moon")
    assert not rules.is_correct("moon", "sun")


def test_hint_never_names_the_secret():
    for secret in rules.SECRETS:
        for n in range(5):
            assert not rules.mentions_secret(secret["id"], rules.fallback_hint(secret["id"], n))


def test_unknown_level_falls_back_to_medium():
    assert rules.level("impossible") == "medium"
    assert rules.LEVELS["hard"]["hints"] == 0


def test_easy_helpers_include_the_answer():
    h = rules.helpers("penguin")
    assert h["first_letter"].lower() == "p" and h["length"] == len("penguin")
    assert "penguin" in [c.lower() for c in h["choices"]]


def test_clean_line_rejects_empty_and_strips_control_characters():
    assert rules.clean_line("is it\x07  big?") == "is it big?"
    try:
        rules.clean_line("   ")
    except rules.BadMove:
        pass
    else:
        raise AssertionError("an empty question should be refused")
