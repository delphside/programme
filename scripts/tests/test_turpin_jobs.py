"""A jobs application and host files per environment (delphside/programme#117's G10): what `turpin` decides,
from the design (§2 `workload`, §9 *no mutual removal*, §11 *Host files per environment*) and the test design
(S131, S145, S151, S160), not from the code. The host's side is in `turpin-jobs*.bats`.
"""

import unittest

from .test_turpin_core import PROFILE

from turpinlib import board, gates, profile  # noqa: E402
from turpinlib.cli import UsageError, parse_args  # noqa: E402
from turpinlib.model import BusinessError, ProfileError, Reason, Workload  # noqa: E402


def prof(extra="", base=PROFILE):
    return profile.parse(base + extra, "app-profile.toml")


class WorkloadKey(unittest.TestCase):
    """S131: an absent `workload` is `service`; `jobs` is `jobs`; anything else is a profile error naming the key."""

    def with_workload(self, line):
        return profile.parse(PROFILE.replace("[turpin]\n", f"[turpin]\n{line}\n", 1), "app-profile.toml")

    def test_absent_is_service(self):
        self.assertEqual(Workload.SERVICE, prof().workload)

    def test_service_and_jobs(self):
        self.assertEqual(Workload.SERVICE, self.with_workload('workload = "service"').workload)
        self.assertEqual(Workload.JOBS, self.with_workload('workload = "jobs"').workload)

    def test_a_value_that_is_neither_names_the_key(self):
        for line in ('workload = "job"', 'workload = ""', "workload = 5"):
            with self.subTest(line):
                with self.assertRaises(ProfileError) as caught:
                    self.with_workload(line)
                self.assertIn("turpin.workload", caught.exception.result.message)


class EnvironmentNames(unittest.TestCase):
    """S160: a name outside `^[a-z0-9][a-z0-9-]*$` is a profile error naming the key, and one given as an argument is
    a usage error naming the argument."""

    def named(self, name):
        return profile.parse(PROFILE + f'\n[environments."{name}"]\nrole = "test"\nssh = "acme-reh"\nlogin = "docker-config"\n',
                             "app-profile.toml")

    def test_conforming_names_are_accepted(self):
        for name in ("e3", "e3-a", "3e"):
            with self.subTest(name):
                self.assertIn(name, self.named(name).environments)

    def test_the_others_are_refused_naming_the_key(self):
        for name in ("E3", "e_3", "-e3", "e3/../x", ""):
            with self.subTest(name):
                with self.assertRaises(ProfileError) as caught:
                    self.named(name)
                self.assertIn("environments.", caught.exception.result.message)

    def test_an_argument_that_does_not_match_is_a_usage_error_naming_it(self):
        from turpinlib.commands import status
        for name in ("E3", "e_3", "-e3", "e3/../x", ""):
            with self.subTest(name):
                with self.assertRaises(UsageError) as caught:
                    parse_args([name], status)
                self.assertIn(repr(name), str(caught.exception))
        self.assertEqual(["e3"], parse_args(["e3"], status).positional)

    def test_an_optional_name_is_checked_only_where_it_is_given(self):
        """S165: `list` takes no name or one; a name given is checked as ever, and a second is too many."""
        from turpinlib.commands import list as list_command
        self.assertEqual([], parse_args([], list_command).positional)
        self.assertEqual(["e3"], parse_args(["e3"], list_command).positional)
        with self.assertRaises(UsageError) as caught:
            parse_args(["E3"], list_command)
        self.assertIn("'E3'", str(caught.exception))
        with self.assertRaises(UsageError):
            parse_args(["e3", "e4"], list_command)

    def test_env_takes_a_name_for_create_and_destroy_and_none_for_list(self):
        """S166: `env list` takes no name; `env create` and `env destroy` need one; another word is no subcommand."""
        from turpinlib.commands import env
        self.assertEqual(["list"], parse_args(["list"], env).positional)
        self.assertEqual(["create", "e3"], parse_args(["create", "e3"], env).positional)
        self.assertEqual(["destroy", "e3"], parse_args(["destroy", "e3"], env).positional)
        for argv in (["list", "e3"], ["create"], ["destroy"], ["nonsense", "e3"], ["nonsense"], [], ["create", "E3"],
                     ["create", "e3", "e4"]):
            with self.subTest(argv):
                with self.assertRaises(UsageError):
                    parse_args(argv, env)


class NoMutualRemoval(unittest.TestCase):
    """S145: two environments of one application on one machine that install host files refuse unless every
    installed `dest` is named for its environment; the set judged is the payload's and the others' installed sets."""

    ENVS = '''
[environments.e3]
role = "test"
ssh = "acme-reh"
login = "docker-config"
host_files = true

[environments.e4]
role = "test"
ssh = "acme-reh"
login = "docker-config"
host_files = true

[environments.e5]
role = "test"
ssh = "acme-reh"
login = "docker-config"
host_files = false
'''

    def setUp(self):
        self.prof = prof(self.ENVS)

    def judge(self, env, templates, installed=None):
        gates.host_files_conflict(self.prof, self.prof.environments[env], templates, installed or {})

    def test_every_dest_naming_its_environment_passes(self):
        self.judge("e3", ["/etc/x@{env}.service", "/opt/{env}/run"])

    def test_one_dest_without_the_placeholder_refuses_naming_the_environments_and_the_dest(self):
        with self.assertRaises(BusinessError) as caught:
            self.judge("e3", ["/etc/x@{env}.service", "/opt/shared"])
        self.assertEqual(Reason.HOST_FILES_CONFLICT.value, caught.exception.result.reason)
        self.assertIn("e3 e4", caught.exception.result.message)
        self.assertIn("/opt/shared", caught.exception.result.message)

    def test_the_environment_that_installs_none_is_not_judged(self):
        self.judge("e5", ["/opt/shared"])
        self.prof = prof(self.ENVS.replace("host_files = true", "host_files = false", 2).replace(
            "[environments.e3]", "[environments.e3]", 1))
        self.judge("e3", ["/opt/shared"])

    def test_an_installed_dest_that_no_template_expands_to_refuses_naming_the_other_environment(self):
        with self.assertRaises(BusinessError) as caught:
            self.judge("e3", ["/opt/{env}/run"], {"e4": ["/opt/old.sh"]})
        self.assertIn("e4", caught.exception.result.message)
        self.assertIn("/opt/old.sh", caught.exception.result.message)

    def test_an_installed_dest_that_a_template_expands_to_passes(self):
        self.judge("e3", ["/opt/{env}/run"], {"e4": ["/opt/e4/run"]})

    def test_another_environments_installed_dest_is_judged_even_where_it_now_installs_none(self):
        with self.assertRaises(BusinessError):
            self.judge("e3", ["/opt/{env}/run"], {"e5": ["/opt/old.sh"]})


class WorkloadReachesTheHost(unittest.TestCase):
    """S151: the payload's profile.json holds `turpin.workload`."""

    def test_the_host_reads_it(self):
        cut = board.shipping_module().host_profile({"application": "a", "turpin": {"workload": "jobs", "candidates": "c"}})
        self.assertEqual({"application": "a", "turpin": {"workload": "jobs"}}, cut)


class OneDefinitionForTheHostAndTheController(unittest.TestCase):
    """docs/1.10, one place for each rule: the environment-name pattern, the `{env}` placeholder and the default
    workload are defined in `lib/common.sh`, and `settings` reads them there, so the two sides cannot differ."""

    def shell_accepts(self, name):
        import subprocess
        from .test_turpin_core import DELIVER
        return subprocess.run(["bash", "-c", '. "$1/lib/common.sh"; env_name_ok "$2"', "_", str(DELIVER), name]).returncode == 0

    def test_the_shell_and_python_accept_the_same_names(self):
        import re
        from turpinlib import settings
        for name in ("e3", "e3-a", "3e", "E3", "e_3", "-e3", "e3/../x", "", "e 3", "e3\n"):
            with self.subTest(name):
                self.assertEqual(re.fullmatch(settings.ENV_NAME_PATTERN, name) is not None, self.shell_accepts(name))

    def test_the_placeholder_and_the_default_workload_are_the_shell_ones(self):
        from turpinlib import settings
        self.assertEqual("{env}", settings.ENV_PLACEHOLDER)
        self.assertEqual(Workload.SERVICE.value, settings.DEFAULT_WORKLOAD)
