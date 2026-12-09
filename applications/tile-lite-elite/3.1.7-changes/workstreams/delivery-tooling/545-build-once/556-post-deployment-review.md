<!-- markdownlint-disable-file MD041 -->
# Post-deployment review: the image carries no environment's configuration

Work package: `delphside/tile-lite-elite#556` *#545 WP C Del 4 of 4: the image
carries no environment's configuration* · delivery: `0.10.2` · reviewed:
2026-12-09

## 1. Was the intended scope delivered?

Checked against the work package's post-deployment table, answered on
2026-11-23 from the owner's reads of production after Turpin deploy #1 and
from `verify.sh`.

| In scope | Delivered | Note |
| --- | --- | --- |
| R1 one build, deployed unchanged everywhere | Yes | Production runs the 0.10.2 record's server and web digests; preview and rehearsal pulled the same build before the release was made |
| R2 no environment's configuration in the image | Yes | Rehearsal (`TLE_UPLOAD=local`) and production (`TLE_UPLOAD=par`) run the same digests, each configured only from its host's state folder `.env` |
| R7 the deploy script built into the image | Yes | Production's deploy record names commit `64179e793de0`, and the hooks ran from that commit's payload |
| R8 every host file installed from the release | Yes | All ten host files equal the release's, both timers are enabled, and the first backup uploaded through the PAR and refreshed its marker |

**Anything deferred**: nothing.

## 2. What happened that was not planned for?

- Nothing failed on production. All five checks passed on the evening of the
  deploy.
- Easier than planned: the package had no rehearsal run of its own.
  `delphside/tile-lite-elite#555`'s run tried its image, joined files and host
  files, so nothing was tested twice.
- `verify.sh` exited 1 after the deploy, on two checks that had nothing to do
  with the release: a Bats test that fails only on the owner's laptop, and the
  HEAD check refusing the 0.10.3 branch that rehearsal ran. The checks were
  answered from its lines, not from its exit status.

## 3. Why — what was the cause?

- The image and the tooling that deploys it rode one branch and one rehearsal
  run, so they were proved together, as production meets them.
- `verify.sh` checks the deployed release, the laptop and whatever rehearsal
  runs in one pass, so its exit status answers a wider question than whether
  the release is live and right. `delphside/tile-lite-elite#559` and
  `delphside/tile-lite-elite#569` met the same thing.

## 4. What happens next?

| Finding | Pre-approved change, requirement or project | Or why no change |
| --- | --- | --- |
| `verify.sh` fails on checks outside the deploy | requirement `delphside/tile-lite-elite#674` *verify.sh fails on checks outside the deploy* | |
| The fallback `deploy.sh` still ships | | It retires in 0.10.3, as Tile Lite Elite's 4.3.3 already says |

## 5. Areas to consider

- **The milestone**: settled with 0.10.2 as shipped; nothing in it had not
  shipped.
- **Testing**: the checks came from `delphside/tile-lite-elite#545`'s
  requirements through its test design; nothing was deferred.
- **The deploy itself**: the first production deploy by Turpin. The milestone
  gate was set aside at the release (Turpin gap T16), and the release record's
  `set_aside` holds why.
- **Environments**: rehearsal held what production got, the same digests.
- **Data**: nothing irreversible.

## 6. Lessons learnt

Where two packages ride one branch, testing their shared artefacts once, under
the package that deploys them, was enough: every production check passed first
time. A verification whose exit status mixes the release with unrelated checks
cannot be trusted by its status alone, which is what the programme asks of it.
