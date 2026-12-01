"""The build runs `Vocalis selftest` on the packaged app, so it must cover every export format (a Windows build once crashed on FLAC/OGG)."""
from vocalis import cli


def test_selftest_exports_every_format(capsys):
    assert cli.cmd_selftest(None) == 0
    out = capsys.readouterr().out
    for fmt in ("MP3", "WAV", "FLAC", "OGG"):
        assert f"{fmt} export" in out
