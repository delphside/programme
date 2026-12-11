"""The countdown to the token `gh` runs on (#309), from the rule in
`sources.token_days_left`: the days to the header's date, in UTC; none where
the header is missing; and none in a cloud session, whose own short-lived
token is not the machine token the countdown is about.

No network: `run_detached` is stubbed, so `gh` is never started."""

import os
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from board import sources


def _answer(header: str | None) -> subprocess.CompletedProcess:
    lines = ["HTTP/2.0 200 OK"]
    if header is not None:
        lines.append(f"Github-Authentication-Token-Expiration: {header}")
    return subprocess.CompletedProcess([], 0, stdout="\n".join(lines) + "\n", stderr="")


def _in_days(days: int) -> str:
    when = datetime.now(timezone.utc) + timedelta(days=days)
    return when.strftime("%Y-%m-%d 10:30:21 UTC")


class TokenDaysLeft(unittest.TestCase):

    def _run(self, remote: str | None, header: str | None):
        """`remote` is `CLAUDE_CODE_REMOTE`'s value, or None to unset it."""
        with mock.patch.dict(os.environ, clear=False), \
             mock.patch.object(sources, "run_detached",
                               return_value=_answer(header)) as run:
            os.environ.pop("CLAUDE_CODE_REMOTE", None)
            if remote is not None:
                os.environ["CLAUDE_CODE_REMOTE"] = remote
            return sources.token_days_left(), run

    def test_counts_days_to_the_header_outside_a_cloud_session(self):
        left, _ = self._run(None, _in_days(67))
        self.assertEqual(left, 67)

    def test_none_where_the_header_is_missing(self):
        left, _ = self._run(None, None)
        self.assertIsNone(left)

    def test_none_in_a_cloud_session_without_asking_gh(self):
        left, run = self._run("true", _in_days(0))
        self.assertIsNone(left)
        run.assert_not_called()

    def test_counts_where_the_variable_is_set_but_not_true(self):
        left, _ = self._run("false", _in_days(5))
        self.assertEqual(left, 5)


if __name__ == "__main__":
    unittest.main()
