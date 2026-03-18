"""Tests for pure-logic services that require no external dependencies."""

import json
import pytest
from datetime import date

from app.services.calorie_calculator import CalorieCalculator
from app.services.voice.audio_convert import infer_format, _ffmpeg_fmt
from app.constants.modes import UnifiedMode, normalize_mode

# ── CalorieCalculator ──────────────────────────────────────────────────

class TestCalorieCalculator:
    def test_calculate_bmr_male(self):
        bmr = CalorieCalculator.calculate_bmr(70, 175, 25, "male")
        expected = int(10 * 70 + 6.25 * 175 - 5 * 25 + 5)
        assert bmr == expected

    def test_calculate_bmr_female(self):
        bmr = CalorieCalculator.calculate_bmr(55, 160, 30, "female")
        expected = int(10 * 55 + 6.25 * 160 - 5 * 30 - 161)
        assert bmr == expected

    def test_calculate_bmr_case_insensitive(self):
        bmr = CalorieCalculator.calculate_bmr(70, 175, 25, "Male")
        expected = int(10 * 70 + 6.25 * 175 - 5 * 25 + 5)
        assert bmr == expected

    def test_calculate_tdee_sedentary(self):
        tdee = CalorieCalculator.calculate_tdee(1500, "sedentary")
        assert tdee == int(1500 * 1.2)

    def test_calculate_tdee_active(self):
        tdee = CalorieCalculator.calculate_tdee(1500, "active")
        assert tdee == int(1500 * 1.725)

    def test_calculate_tdee_unknown_level_defaults_sedentary(self):
        tdee = CalorieCalculator.calculate_tdee(1500, "unknown")
        assert tdee == int(1500 * 1.2)

    def test_calculate_bmi(self):
        bmi = CalorieCalculator.calculate_bmi(70, 175)
        assert bmi == round(70 / (1.75 ** 2), 1)

    def test_get_bmi_category_underweight(self):
        assert CalorieCalculator.get_bmi_category(17.0) == "偏瘦"

    def test_get_bmi_category_normal(self):
        assert CalorieCalculator.get_bmi_category(22.0) == "正常"

    def test_get_bmi_category_overweight(self):
        assert CalorieCalculator.get_bmi_category(26.0) == "偏胖"

    def test_get_bmi_category_obese(self):
        assert CalorieCalculator.get_bmi_category(30.0) == "肥胖"

    def test_get_recommended_calories(self):
        result = CalorieCalculator.get_recommended_calories(2000)
        assert result["weight_loss"] == 1600
        assert result["maintenance"] == 2000
        assert result["weight_gain"] == 2200

    def test_calculate_age(self):
        today = date.today()
        birth = date(today.year - 25, today.month, today.day)
        assert CalorieCalculator.calculate_age(birth) == 25

    def test_calculate_age_before_birthday(self):
        today = date.today()
        if today.month < 12:
            birth = date(today.year - 25, 12, 28)
        else:
            birth = date(today.year - 25, 1, 1)
        age = CalorieCalculator.calculate_age(birth)
        assert isinstance(age, int)

    def test_get_full_profile(self):
        result = CalorieCalculator.get_full_profile(
            weight_kg=70, height_cm=175, gender="male", age=25, activity_level="moderate"
        )
        assert "bmr" in result
        assert "tdee" in result
        assert "bmi" in result
        assert "bmi_category" in result
        assert "recommended_calories" in result
        assert "activity_description" in result
        assert result["bmi_category"] == "正常"

    def test_get_full_profile_unknown_activity(self):
        result = CalorieCalculator.get_full_profile(
            weight_kg=70, height_cm=175, gender="female", age=30, activity_level="xyz"
        )
        assert result["activity_description"] == "未知活动水平"


# ── audio_convert ──────────────────────────────────────────────────────

class TestAudioConvert:
    def test_infer_format_m4a(self):
        assert infer_format("recording.m4a") == "m4a"

    def test_infer_format_aac(self):
        assert infer_format("audio.aac") == "aac"

    def test_infer_format_mp3(self):
        assert infer_format("song.mp3") == "mp3"

    def test_infer_format_wav(self):
        assert infer_format("test.wav") == "wav"

    def test_infer_format_none(self):
        assert infer_format(None) == "m4a"

    def test_infer_format_empty(self):
        assert infer_format("") == "m4a"

    def test_infer_format_unknown(self):
        assert infer_format("file.ogg") == "m4a"

    def test_ffmpeg_fmt_known(self):
        assert _ffmpeg_fmt("m4a") == "m4a"
        assert _ffmpeg_fmt("aac") == "aac"
        assert _ffmpeg_fmt("mp3") == "mp3"
        assert _ffmpeg_fmt("wav") == "wav"

    def test_ffmpeg_fmt_unknown(self):
        assert _ffmpeg_fmt("ogg") == "m4a"


# ── UnifiedMode ────────────────────────────────────────────────────────

class TestUnifiedModes:
    def test_normalize_none_returns_default(self):
        assert normalize_mode(None, default=UnifiedMode.STANDARD) == UnifiedMode.STANDARD

    def test_normalize_enum_passthrough(self):
        assert normalize_mode(UnifiedMode.CONSERVATIVE) == UnifiedMode.CONSERVATIVE

    def test_normalize_string_conservative(self):
        assert normalize_mode("conservative") == UnifiedMode.CONSERVATIVE

    def test_normalize_string_exploratory(self):
        assert normalize_mode("exploratory") == UnifiedMode.EXPLORATORY

    def test_normalize_legacy_alias(self):
        assert normalize_mode("recommended") == UnifiedMode.CONSERVATIVE
        assert normalize_mode("explorer") == UnifiedMode.EXPLORATORY
        assert normalize_mode("balanced") == UnifiedMode.STANDARD

    def test_normalize_unknown_raises(self):
        with pytest.raises(ValueError, match="Unsupported mode"):
            normalize_mode("xxx")


