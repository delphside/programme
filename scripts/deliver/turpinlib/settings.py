"""The client's product settings, in one module (docs/1.10: settings are one code
module per area). Each is a starting value, set from the first runs' call times
and revisited from the run log (design §13).

Deployment settings (where things are) are environment variables, named here
and read where they are used.
"""

import re
from pathlib import Path

# A registry call and an `ssh` call that may be retried get three attempts,
# waiting 2 seconds, then 4 (design §13).
RETRY_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = (2, 4)

# A registry call times out after 300 seconds.
REGISTRY_CALL_TIMEOUT = 300
# A `docker image inspect` of a local build. A guess, as the others are.
DOCKER_INSPECT_TIMEOUT = 60
# A git call, `fetch` included. A guess, as the others are.
GIT_CALL_TIMEOUT = 120

# Over `ssh`: `turpin-host status --json`, a login and `allowlist` after 60
# seconds; `host-install`'s install after 300. Both are guesses.
HOST_CALL_TIMEOUT = 60
HOST_INSTALL_TIMEOUT = 300

# An environment's `pull_timeout` when its profile names none: an application's
# unmeasured value, which `turpin-host` has always defaulted to.
PULL_TIMEOUT_DEFAULT = 300

# `--wait[=MIN]` checks each minute, for 60 minutes by default.
WAIT_DEFAULT_MINUTES = 60
WAIT_POLL_SECONDS = 60

# The run logs kept per command on a machine.
RUN_LOGS_KEPT = 20

# Environment variables that say where things are.
ENV_REPO = "TURPIN_REPO"              # the application's checkout, read only on a passed-on or timed run
ENV_PROFILE = "TURPIN_PROFILE"        # the profile `turpin env` hands `turpin-host env`; no `turpin` run takes its profile from it
ENV_CONFIG_DIR = "TURPIN_CONFIG_DIR"  # where APP.env is, else ~/.config/turpin
ENV_LOG_DIR = "TURPIN_LOG_DIR"        # where run logs go, else the XDG state folder
ENV_GH_REPO = "TURPIN_GH_REPO"        # the GitHub repository, else the origin URL's
ENV_HOST_BIN = "TURPIN_HOST_BIN"      # `turpin-host` on this machine, else the one beside `turpin`

PROFILE_FILE = "app-profile.toml"

# The annotated tag that names the commit production runs (design §9, *The production tag*): moved by a
# production deploy whose check passed and by a production rollback, never read as a release tag. It sits in
# its own folder, `deployed/`, which `gitrepo.fetch_tags` and `board/pin.py` rely on.
DEPLOYED_TAG = "deployed/production"
WITHDRAWN_TAGS = "withdrawn/"      # the prefix of the tag recording a release as withdrawn, before its version

# An environment's name, in the profile and for an ephemeral one: a path component of its state folder, its run
# folder and a host file's destination, so it holds no `/` or `..`. `lib/common.sh`'s `ENV_NAME_PATTERN` is the
# same pattern, for the host.
def _shell_setting(name: str) -> str:
    """A value `lib/common.sh` defines for the host and the controller alike: one definition, read here."""
    text = (Path(__file__).resolve().parents[1] / "lib" / "common.sh").read_text()
    found = re.search(rf"^{name}=(?:'([^']*)'|(\S+))\s*$", text, re.M)
    if found is None:
        raise RuntimeError(f"lib/common.sh does not define {name}")
    return found.group(1) if found.group(1) is not None else found.group(2)


ENV_NAME_PATTERN = _shell_setting("ENV_NAME_PATTERN")
ENV_PLACEHOLDER = _shell_setting("ENV_PLACEHOLDER")        # a host file's `dest` is expanded with the environment's name
DEFAULT_WORKLOAD = _shell_setting("WORKLOAD_SERVICE")      # what an absent `[turpin].workload` is

# The registry adapter (design §3 *The registry address*, *Logins*). Read from
# the machine's `APP.env`, or the host's `.env`; never from the profile.
ENV_REGISTRY = "TURPIN_REGISTRY"                # REGISTRY_HOST/NAMESPACE
ENV_REGISTRY_USER = "TURPIN_REGISTRY_USER"      # the login name an `oci-*` kind presents
ENV_TOKEN_CMD = "TURPIN_OCI_TOKEN_CMD"          # prints a short-lived registry token
ENV_COMPARTMENT = "TURPIN_OCI_COMPARTMENT"      # the compartment holding candidates, for a removal
ENV_OCI_CONFIG_FILE = "OCI_CLI_CONFIG_FILE"     # an API key's configuration, else ~/.oci/config

# An `oci-*` login is made again before a registry call once it is this many seconds old.
# Half the hour OCIR's token endpoint gives a token (`expires_in: 3600`, observed in
# delphside/programme#339), so a call starting just before this age still has about half an
# hour of token.
OCI_LOGIN_RENEW_AFTER = 30 * 60

# A short SHA given as an argument must have at least this many characters: git's
# default abbreviation, so a prefix of fewer is a typo.
SHORT_SHA_MIN = 7

# A tag is at most 128 characters (the OCI Distribution Specification). `SHA-IMAGE` and
# `VERSION-IMAGE` start with at most 41 of them: a 40-character SHA and the hyphen.
TAG_MAX_LENGTH = 128
TAG_PREFIX_LENGTH = 41

# A tool's error text kept in a result's metadata is cut here: enough for a stack
# of messages, short enough for a log line. A guess, as the timeouts are.
ERROR_TEXT_MAX = 2000

# A `turpin` called by another `turpin` (design §6 *Interruption*, §7): the caller sets it,
# since `ssh` carries no environment, so the called side reports its gates and its result as
# lines on standard error (`@gate`, `@result`) and reads its input as the caller's protocol.
ENV_CALLED = "TURPIN_CALLED"
# A build typed on the builder's own host builds there rather than passing itself on (design §7).
ENV_ON_BUILD_HOST = "TURPIN_ON_BUILD_HOST"
ENV_BIN = "TURPIN_BIN"                # `turpin` on this machine, else the entry script beside `turpinlib`

# Over `ssh`, a login: the same limit as a host's (design §13).
LOGIN_CALL_TIMEOUT = HOST_CALL_TIMEOUT

# The `TURPIN_*` values a build argument may be taken from (`[turpin.build].args`), named without the
# prefix: the commit, its first seven characters, the version and the time the build started.
BUILD_ARG_SOURCES = ("SHA", "SHORT_SHA", "VERSION", "CREATED")
SHORT_SHA_LENGTH = 7
