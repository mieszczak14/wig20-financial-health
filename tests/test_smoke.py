from typer.testing import CliRunner

from wig20_analytics import __version__
from wig20_analytics.cli import app


def test_version_command() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__
