from animevault.ui.settings_service import LocalizationService, Settings


def test_japanese_catalog_translates_common_application_and_dashboard_labels():
    catalog = LocalizationService.get_catalog("ja")

    assert catalog["Settings"] == "設定"
    assert catalog["Whole library"] == "ライブラリ全体"
    assert catalog["Personal activity"] == "個人の利用履歴"
    assert LocalizationService.get_catalog("en")["Settings"] == "Settings"


def test_language_setting_is_independent_of_title_language_and_date_format():
    settings = Settings.from_dict(
        {
            "language": {
                "lang": "ja",
                "titles": "Native",
                "date": "YYYY-MM-DD",
            }
        }
    )

    assert settings.language == {
        "lang": "ja",
        "titles": "Native",
        "date": "YYYY-MM-DD",
    }


def test_all_supported_locales_are_persisted_as_stable_identifiers():
    assert len(LocalizationService.SUPPORTED_LANGUAGES) == 12
    for locale in LocalizationService.SUPPORTED_LANGUAGES:
        settings = Settings.from_dict({"language": {"lang": locale}})
        assert settings.language["lang"] == locale
        assert LocalizationService.LANGUAGE_LABELS[locale]
        assert "Settings" in LocalizationService.get_catalog(locale)


def test_legacy_language_names_migrate_to_locale_identifiers():
    assert Settings.from_dict({"language": {"lang": "English"}}).language["lang"] == "en"
    assert Settings.from_dict({"language": {"lang": "日本語"}}).language["lang"] == "ja"
    assert Settings.from_dict({"language": {"lang": "Español"}}).language["lang"] == "es"
    assert Settings.from_dict({"language": {"lang": "unsupported"}}).language["lang"] == "en"


def test_core_translations_and_rtl_direction_are_available_for_every_locale():
    for locale in LocalizationService.SUPPORTED_LANGUAGES:
        catalog = LocalizationService.get_catalog(locale)
        if locale == "en":
            assert catalog["Settings"] == "Settings"
            continue
        assert catalog["Settings"] != "Settings"
        assert catalog["Dashboard"] != "Dashboard"

    assert LocalizationService.is_rtl("ar")
    assert LocalizationService.is_rtl("ur")
    assert not LocalizationService.is_rtl("fa")


def test_translation_completeness_checker_exposes_missing_keys():
    report = LocalizationService.check_catalogs()

    assert set(report) == set(LocalizationService.SUPPORTED_LANGUAGES)
    assert report["en"]["missing"] == []
    assert report["ja"]["missing"] == []
    assert "Help" in report["hi"]["missing"]


def test_dashboard_draft_translations_are_loaded_and_flagged_for_review():
    report = LocalizationService.check_catalogs()

    assert LocalizationService.MACHINE_TRANSLATION_DRAFT_LOCALES == {
        "hi", "ko", "zh-Hans", "es", "ar", "fr", "bn", "pt", "id", "ur",
    }
    for locale in LocalizationService.SUPPORTED_LANGUAGES:
        assert "Dashboard unavailable" not in report[locale]["missing"]
        assert report[locale]["unused"] == []
        assert report[locale]["empty"] == []
        assert report[locale]["invalid_interpolation"] == []
