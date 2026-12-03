import os

from twenty import settings


def test_environment_wins_over_settings_file(monkeypatch):
    settings.save({"TQ_TEST_VALUE": "from-file"})
    assert settings.get("TQ_TEST_VALUE") == "from-file"
    monkeypatch.setenv("TQ_TEST_VALUE", "from-env")
    assert settings.get("TQ_TEST_VALUE") == "from-env"
    monkeypatch.setenv("TQ_TEST_VALUE", "")  # empty counts as missing
    assert settings.get("TQ_TEST_VALUE") == "from-file"


def test_save_merges_and_empty_removes():
    settings.save({"TQ_A": "1", "TQ_B": "2"})
    settings.save({"TQ_A": ""})
    assert settings.get("TQ_A") == "" and settings.get("TQ_B") == "2"


def test_data_folder_comes_from_twenty_data_dir():
    assert str(settings.data_dir()) == os.environ["TWENTY_DATA_DIR"]
    assert settings.settings_file().parent == settings.data_dir()


def test_mask_shows_only_the_last_four():
    assert settings.mask("sk-abcdefgh1234") == "••••1234"
    assert settings.mask("") is None
