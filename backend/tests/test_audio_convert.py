"""Tests for audio_convert module."""

import subprocess
import pytest
from unittest.mock import patch, MagicMock

from app.services.voice.audio_convert import (
    _ffmpeg_fmt,
    infer_format,
    to_pcm16_16k_mono,
)


class TestFfmpegFmt:
    def test_known_formats(self):
        assert _ffmpeg_fmt("m4a") == "m4a"
        assert _ffmpeg_fmt("aac") == "aac"
        assert _ffmpeg_fmt("mp3") == "mp3"
        assert _ffmpeg_fmt("wav") == "wav"

    def test_unknown_defaults_to_m4a(self):
        assert _ffmpeg_fmt("ogg") == "m4a"
        assert _ffmpeg_fmt("flac") == "m4a"
        assert _ffmpeg_fmt("") == "m4a"


class TestInferFormat:
    def test_none_filename(self):
        assert infer_format(None) == "m4a"

    def test_empty_filename(self):
        assert infer_format("") == "m4a"

    def test_m4a(self):
        assert infer_format("voice.m4a") == "m4a"
        assert infer_format("file_m4a_something") == "m4a"

    def test_aac(self):
        assert infer_format("voice.aac") == "aac"

    def test_mp3(self):
        assert infer_format("song.mp3") == "mp3"

    def test_wav(self):
        assert infer_format("audio.wav") == "wav"

    def test_unknown(self):
        assert infer_format("audio.ogg") == "m4a"

    def test_case_insensitive(self):
        assert infer_format("Voice.M4A") == "m4a"
        assert infer_format("song.MP3") == "mp3"


class TestToPcm16:
    @patch("app.services.voice.audio_convert.subprocess.run")
    def test_success(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout=b"\x00\x01\x02\x03")
        result = to_pcm16_16k_mono(b"fake audio", fmt="m4a")
        assert result == b"\x00\x01\x02\x03"
        mock_run.assert_called_once()

    @patch("app.services.voice.audio_convert.subprocess.run")
    def test_ffmpeg_failure(self, mock_run):
        mock_run.return_value = MagicMock(returncode=1, stdout=b"")
        result = to_pcm16_16k_mono(b"fake audio", fmt="m4a")
        assert result is None

    @patch("app.services.voice.audio_convert.subprocess.run")
    def test_empty_stdout(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout=b"")
        result = to_pcm16_16k_mono(b"fake audio", fmt="m4a")
        assert result is None

    @patch("app.services.voice.audio_convert.subprocess.run")
    def test_file_not_found(self, mock_run):
        mock_run.side_effect = FileNotFoundError("ffmpeg not found")
        result = to_pcm16_16k_mono(b"fake audio")
        assert result is None

    @patch("app.services.voice.audio_convert.subprocess.run")
    def test_timeout(self, mock_run):
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="ffmpeg", timeout=30)
        result = to_pcm16_16k_mono(b"fake audio")
        assert result is None
