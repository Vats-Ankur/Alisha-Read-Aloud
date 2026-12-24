from read_aloud import config


def _folders(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "APP_DIR", tmp_path / "roaming" / "Read Aloud")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "local" / "Read Aloud")
    old = tmp_path / "roaming" / config.LEGACY_NAME
    old.mkdir(parents=True)
    (old / "settings.json").write_text('{"speed": 1.3}', encoding="utf-8")
    return old


def test_settings_saved_under_the_previous_name_are_moved(monkeypatch, tmp_path):
    old = _folders(monkeypatch, tmp_path)
    config.migrate_legacy_folders()
    assert not old.exists()
    assert (config.APP_DIR / "settings.json").read_text(encoding="utf-8") == '{"speed": 1.3}'


def test_existing_new_folder_is_never_overwritten(monkeypatch, tmp_path):
    old = _folders(monkeypatch, tmp_path)
    config.APP_DIR.mkdir(parents=True)
    config.migrate_legacy_folders()
    assert old.exists()
    assert not (config.APP_DIR / "settings.json").exists()
