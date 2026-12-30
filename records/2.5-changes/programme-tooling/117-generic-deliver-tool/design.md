<!-- markdownlint-disable-file MD013 -->
# Turpin: design

Design for delphside/programme#117, which introduces Turpin, a generic tool to
build and deliver application images. The tool implements the generic rules for
releasing application images described in
[docs/1.2 *Making a release, then deploying it*](../../../../docs/1.2-change-lifecycle.md#making-a-release-then-deploying-it).
Its decisions are in #117's body.

Two applications are building implementations alongside it, and they ship with
it in the same release:

- Tile Lite Elite: delphside/tile-lite-elite#545 (work packages
  delphside/tile-lite-elite#555 and delphside/tile-lite-elite#556).
- Dark Portal: delphside/dark-portal#11 (delphside/dark-portal#15).

Once the projects are delivered, this project document will be moved into
permanent design documents. Application implementation details will be split
out into application-specific documents:

- deployment views ([§7](#7-deployment-model))
- profile and hooks ([§8](#8-profile-and-hooks))
- registry policies and logins ([§3](#3-oci-registry-integration))

## 1. As-is

| | Tile Lite Elite | Dark Portal |
| --- | --- | --- |
| build | `scripts/deliver/deploy.sh` builds each commit once on the owner's laptop into a local tarball, `artifacts/SHA.tar.gz`, shared by every environment | none yet |
| store | none: the tarball is copied to each host with `scp` | registry repositories `dark-portal/candidates` and `dark-portal/releases` exist (delphside/dark-portal#14), nothing pushed |
| release | until 0.10.0, inside `deploy.sh` after the production deploy: tag `prod-X.Y.Z`, GitHub Release, bump `main`, settle the milestone. 0.10.1 was released by hand at rehearsal pass, as the annotated tag `v0.10.1` (2026-10-27) | none yet |
| deploy | `deploy.sh` from the operator's working tree, over ssh. Its gates count themselves and refuse if one did not run: on the remote, CI green with e2e, pull request, schema, version, milestone, preview and rehearsal `/health` short SHA | none yet |
| configuration | Caddyfile baked into the web image; compose file copied from the commit; secrets in each host's `.env`; preview uses its own compose file and `Caddyfile.preview` from the working tree | designed in delphside/dark-portal#11 |
| rollback | retags `:previous` and restores a snapshot; the earlier compose file is not restored | designed in delphside/dark-portal#11 |

## 2. The tool

### Overview

*Turpin* is the programme's generic tool for building, releasing and
deploying application images.

Builds are stored in two repositories: `candidates` and `releases`.

The process in short is:

1. A commit is built and stored in the candidates repository (the key is the
   commit's SHA).
2. From the candidates repository it is deployed to non-production
   environments for testing.
3. After testing, the build is promoted to a release: all release checks are
   done, it is assigned a fixed application version (semver), and it is stored
   in the releases repository.
4. From the releases repository it is deployed into the production environment.

The repositories contain image sets
([§3](#3-oci-registry-integration)), which are the same for every environment
and are tagged by commit in candidates and by version in releases (by commit
for an unrecorded deploy). One image of each set also carries the payload, the
files a host runs to deploy the set. Environment-specific information, secrets
included, is stored in each environment's `.env` file. A deployment needs an
image set from a repository and an environment's `.env` file.

Turpin is made of two CLI *programs*. `turpin`, the Turpin client, is a Python
program. It is run from a checkout of the application and can be close to the
user. `turpin-host`, a Bash script, is deployed on the machine where it carries
out its action. Mainly it is invoked from `turpin`, but it can also be invoked
directly. It is installed by `host-install`.

Turpin exposes CLI *commands*, each of which is a program and a subcommand,
such as `turpin build` or `turpin-host deploy`, typed by a person or sent by
another component.

A *component* is a set of related commands with a common
responsibility and shared credentials. The commands in a component may be
implemented across both programs, but all run on the same machine, with the
exception of the deployer, which runs beside each application environment it
changes. This is specified in the [deployment model](#7-deployment-model).

The deployment model is flexible.  Many copies of the programs can be deployed
to wherever particular commands need to run. The application's profile,
`app-profile.toml`, defines where each command runs.

There are four components:

| Component | Responsibility | Commands it runs |
| --- | --- | --- |
| controller | decides what ships, and is the only component that changes `main`, git tags and the board | `turpin release`, `deploy`, `settle`, `rollback`, `status`, `list`, `env list`, `prune`, `login`, `host-install`, `withdraw` |
| builder | builds each commit once, and owns the candidates | `turpin build`; `turpin remove`, which `prune` sends it |
| release copier | writes releases | `turpin promote`, which `release` and `deploy --unrecorded` send it |
| deployer | changes one application environment, by one locked, restorable path | `turpin-host deploy`, `rollback`, `status`, `allowlist`, `env`, `root-ops`; `turpin env create`, `destroy`, typed on the environment's host |

`turpin login COMPONENT` makes the component's login on that component's
machine: through `turpin` for the controller, builder and copier, and through
`turpin-host login` for a deployer.

Both programs are installed and run directly on their machine by a Linux user;
only the application runs in Docker, started by the deployer with
`docker compose`, or, for a [`jobs` workload](#application-environments), by
its own timers. They integrate with OCI Registry, which holds the images
([§3](#3-oci-registry-integration)), and GitHub, which holds the code and
tracks each delivery ([§4](#4-github-integration)).

### Application environments

An *application environment* is one running copy of the application, with an
*environment role* that [gates](#9-gates-and-checks) key on.

| Environment role | Reads | Gates that key on it |
| --- | --- | --- |
| `preview` | candidates | none beyond every deploy's |
| `test` | candidates | none beyond every deploy's |
| `rehearsal` | candidates | release reads what it runs; each [cycle](#stages) starts at production's level, production's current release deployed first |
| `production` | releases only | needs a [record](#10-the-release-and-its-record); [settle](#12-settling) follows (a check) |

An application has one *workload*, the kind of thing its environments run:
`service`, which keeps containers running, deployed by `docker compose up`, or
`jobs`, whose containers run to completion when a timer of the application
starts them, so the deploy leaves none running. The names follow Kubernetes's
Deployment and Job. A profile's `workload` key sets it
([§8](#8-profile-and-hooks)); absent, it is `service`.

### Domain model

**The client's code speaks in a few types.** Each is a frozen dataclass or an
enumeration in `model.py`, except `GateRequest` and `GateResult`, which are the
board model's own, in `scripts/board/release.py`; `GateResult` is not frozen.
The [registry port](#operations) takes and gives them.

A component's *credential kind* is how its registry login is made:
`docker-config`, `oci-api-key` or `oci-instance-principal`, named by the
profile's `login` ([logins](#logins)). Each kind starts from a `Credential` of
one *form*: `docker-config` from an auth token, `oci-api-key` from an API key,
`oci-instance-principal` from an instance principal. A `Credential` used for
the Artifacts API makes no registry login and has no kind: the builder's
*removal credential* is one, of form API key or instance principal.

| Type | Purpose | Fields |
| --- | --- | --- |
| `Version` | a release's version, ordered as semver | `major`, `minor`, `patch` |
| `Digest` | an image digest: `sha256:` and 64 hexadecimal characters | the text |
| `Image` | one image as the registry holds it | `name` (from the profile's `images`), `digest`, `revision` and `created` (its labels) |
| `Build` | one commit's image set, built once and stored in candidates | `commit` (the full SHA), `images` (each image name to its `Digest`) |
| `ReleaseRecord` | a release's record, read and written whole | the fields of [§10](#10-the-release-and-its-record)'s record, with `version` a `Version` and `images` as a `Build`'s |
| `Role` | what an environment is for, which gates key on | an enumeration: `preview`, `test`, `rehearsal`, `production` ([roles](#application-environments)) |
| `Environment` | one application environment in the profile | `name`, `role`, `machine` (the controller, or an `ssh` alias), `login` (its credential kind), `project`, `url`, `lock`, `pull_timeout`, `host_files`, `join` |
| `Credential` | one way a component proves who it is to Oracle | `form` (an auth token, an API key or an instance principal), `api` (the registry API or the Artifacts API, [§3](#the-protocol)) |
| `Component` | whose credentials an operation uses | `kind` (an enumeration: controller, builder, copier, deployer), `environment` (a deployer's `Environment`, else none), `login` (its credential kind), `credentials` (each `Credential` it holds: Tile Lite Elite's builder holds an auth token and an API key) |
| `Repository` | one of the application's two repositories | `kind` (candidates or releases), `name` (`APP/candidates`) |
| `Deployed` | what an environment runs (for `jobs`, has in place), as `turpin-host status` reports it | `state`, with the run folder's `state`, `pending` and the last request's `request_id` and outcome, from the host's `state.json`; for `current` and `previous`, the `Build`, the `ReleaseRecord` where there is one and when it was deployed |
| `Profile` | the application's profile at a commit or in the working tree | the keys of [§8](#8-profile-and-hooks), with `environments` as `Environment`s |
| `GateRequest` | what the release gate needs that the board does not hold; the [board model](#the-board-model)'s own type | `plan`, `version`, `sha`, `range`, `carry_from`, `prefixes`, `valid` (the tags of the valid releases in the range), `emergency`, `milestone_set_aside`, `confirmed` (each with its reason) |
| `GateResult` | the release gate's answer; the board model's own type | `gates` (each a verdict: `name`, `passed`, `message`, `reported`), `notes`, `carries`, `plan`, `unconfirmed` (each finding a person could confirm) |
| `Result` | how an operation or a command ended, as [docs/1.10](../../../../docs/1.10-development-standards.md#what-a-scripts-exit-status-means)'s result object ([§6](#errors-results-and-the-pivot)) | `outcome` (ok, warning, error or fatal); for an error or a fatal one, `type` (business, technical or unexpected) and, for a technical one, `blip`; `reason`, `domain`, `message`, `metadata`, `violations` (each a refused value's `field`, `value`, `limit` and `reason`), `cause` (the `Result` from below, or none) |

**An error is raised as a `ProgrammeError`**: a `BusinessError`, a
`TechnicalError` or an `UnexpectedError`, in `model.py`, each carrying its
`Result`. One raised in answer to another is raised `from` it, and its
result's `cause` is the other's result.

### The process

Three views of the process: who calls whom ([component view](#component-view)),
which command starts which ([command flow](#command-flow)), and the order of a
release ([stages](#stages)).

The diagrams here and in later sections use the programme's
[diagram views](https://github.com/delphside/tile-lite-elite/blob/main/docs/diagrams/README.md#which-view-a-diagram-takes-and-saying-so).
In every flowchart, each box is coloured by what this change does to it: green
new, yellow changed, grey unchanged
([change state](https://github.com/delphside/tile-lite-elite/blob/main/docs/diagrams/README.md#change-state)).
Every line is new unless labelled unchanged. The registry's repositories are new
for Tile Lite Elite and already exist for Dark Portal.

#### Component view

Each component's box names the commands it runs. Each arrow is labelled with
what it carries.

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart TB
  OWN(["<i>owner</i><br>[Person]"])
  TIMER(["<i>timer</i><br>[Software System: systemd timer]<br>Dark Portal's"])
  CTL["<i>controller</i><br>[Component]<br>turpin release, deploy, settle, rollback,<br>status, list, env list, prune, login, host-install,<br>withdraw"]
  BLD["<i>builder</i><br>[Component]<br>turpin build;<br>turpin remove"]
  COPY["<i>release copier</i><br>[Component]<br>turpin promote"]
  DEP["<i>deployer</i><br>[Component]<br>turpin-host deploy, rollback, status,<br>allowlist, env, root-ops;<br>turpin env create, destroy"]
  subgraph OCIR["OCI Registry"]
    CAND[("<i>APP/candidates</i><br>[Container: OCI repository]")]
    REL[("<i>APP/releases</i><br>[Container: OCI repository]")]
  end
  GH["<i>GitHub</i><br>[Software System]<br>tags, Releases, milestones, board"]
  BM["<i>board model</i><br>[Container: Python]<br>GitHub adapter, reused"]
  CTL -->|"gate, checks, name, settle, publish"| BM
  BM -->|"milestones, issues, Project State,<br>workflow runs or commit statuses, Release"| GH
  BLD -->|"image set SHA-IMAGE, payload inside"| CAND
  GH -->|"fetch the commit (git)"| BLD
  CAND -->|"read: digests, tags"| CTL
  REL -->|"read: digests, records"| CTL
  CTL -->|"remove request (JSON):<br>commit, image, digest; keep"| BLD
  BLD -->|"remove candidates (Artifacts API)"| CAND
  CTL -->|"promote request (JSON)"| COPY
  CAND -->|"image set, by digest"| COPY
  COPY -->|"image set, VERSION-record"| REL
  CTL -->|"deploy request (JSON)"| DEP
  CAND -->|"pull: preview, test, rehearsal"| DEP
  REL -->|"pull: production"| DEP
  CTL -->|"tag, bump main (git)"| GH
  GH -->|"read: the record (tag message)"| CTL
  OWN -->|"turpin release, deploy, settle, rollback,<br>status, list, prune, login, host-install,<br>withdraw [shell]"| CTL
  OWN -->|"turpin build REF<br>[shell]"| BLD
  TIMER -->|"turpin build<br>[systemd unit]"| BLD
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class TIMER,CTL,BLD,COPY,DEP,CAND,REL new
  class BM changed
  class OWN,GH unchanged
```

#### Command flow

A component view: who starts each command, what it is given (its parameters),
and which `turpin` or `turpin-host` command it runs with what request.
[§6](#6-commands) lists each request's fields.

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart LR
  OWN(["<i>owner</i><br>[Person]"])
  TIMER(["<i>timer</i><br>[Software System: systemd timer]<br>Dark Portal's"])
  BUILD["<i>builder</i><br>[Component]<br>turpin build REF"]
  REL["<i>controller</i><br>[Component]<br>turpin release --expect VERSION"]
  DEP["<i>controller</i><br>[Component]<br>turpin deploy ENV REF"]
  SET["<i>controller</i><br>[Component]<br>turpin settle VERSION"]
  RB["<i>controller</i><br>[Component]<br>turpin rollback ENV"]
  READ["<i>controller</i><br>[Component]<br>turpin status ENV, list [ENV], env list"]
  PR["<i>controller</i><br>[Component]<br>turpin prune"]
  LG["<i>controller</i><br>[Component]<br>turpin login COMPONENT"]
  HI["<i>controller</i><br>[Component]<br>turpin host-install ENV"]
  ENV["<i>deployer</i><br>[Component]<br>turpin env create, destroy NAME"]
  COPY["<i>release copier</i><br>[Component]<br>turpin promote APP"]
  BDEL["<i>builder</i><br>[Component]<br>turpin remove APP"]
  HLG["<i>any component</i><br>[Component]<br>turpin login COMPONENT, or<br>turpin-host login APP deployer ENV"]
  HST["<i>deployer</i><br>[Component]<br>turpin-host status APP ENV"]
  HDEP["<i>deployer</i><br>[Component]<br>turpin-host deploy APP ENV"]
  HRB["<i>deployer</i><br>[Component]<br>turpin-host rollback APP ENV"]
  AL["<i>deployer</i><br>[Component]<br>turpin-host allowlist APP"]
  HENV["<i>deployer</i><br>[Component]<br>turpin-host env create, destroy NAME"]
  ROOT["<i>deployer</i><br>[Component]<br>turpin-host root-ops, by sudo"]
  TIMER --> BUILD
  OWN --> BUILD
  OWN --> REL
  OWN --> DEP
  OWN --> SET
  OWN --> RB
  OWN --> READ
  OWN --> PR
  OWN --> LG
  OWN --> HI
  OWN --> ENV
  REL -->|"candidates, releases, digests, record"| COPY
  DEP -->|"--unrecorded: digests, SHA-IMAGE tags"| COPY
  REL -->|"state"| HST
  DEP -->|"what runs now"| HST
  DEP -->|"SHA, version, images by digest, role, record, join"| HDEP
  DEP -->|"VERSION"| SET
  RB -->|"role, repo, lock, project"| HRB
  READ -->|"APP ENV --json"| HST
  PR -->|"APP ENV --json"| HST
  PR -->|"commit, image, digest; keep"| BDEL
  LG -->|"user, token on standard input"| HLG
  HI -->|"installs turpin-host, then host files, user prefix"| AL
  ENV --> HENV
  HDEP -->|"host files"| ROOT
  HRB -->|"host files"| ROOT
  HENV -->|"user, folders"| ROOT
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class TIMER,BUILD,REL,DEP,SET,RB,READ,PR,LG,HI,ENV,COPY,BDEL,HLG,HST,HDEP,HRB,AL,HENV,ROOT new
  class OWN unchanged
```

#### Stages

A dynamic view of a change's stages, in order:

- A solid arrow is a request: a command, or a call that asks another
  component to act.
- A dashed arrow is data moving.
- The two repositories are shaded.

Images move only between the builder, the repositories, the copier and the
deployers. The controller sends requests, reads the record from the release's
tag and pushes the tag and the bump to GitHub.

```mermaid
%%{init: {"themeVariables": {"noteBkgColor": "#ddf4ff", "noteBorderColor": "#54aeff", "noteTextColor": "#0a3069"}}}%%
sequenceDiagram
  participant DEV as development environment<br>[Deployment Node]
  participant GH as GitHub<br>[Software System]
  participant CN as controller<br>[Component]
  participant BE as builder<br>[Component]
  box rgb(251,239,255) candidates
    participant C as APP/candidates<br>[Container: OCI repository]
  end
  participant PV as deployer, preview or test<br>[Component]
  participant H as deployer, rehearsal<br>[Component]
  participant RC as release copier<br>[Component]
  box rgb(255,241,229) releases
    participant R as APP/releases<br>[Container: OCI repository]
  end
  participant P as deployer, production<br>[Component]
  Note over DEV,P: 1. Develop
  Note over DEV: code, unit tests
  DEV-->>GH: the branch's commits (git push)
  Note over GH: CI: the required checks
  Note over DEV,P: 2. Build
  CN->>BE: turpin build SHA
  GH-->>BE: the commit (git fetch)
  BE-->>C: image set SHA-IMAGE, payload inside (once)
  Note over DEV,P: 3. Try and test
  CN->>PV: turpin deploy preview SHA, or test
  C-->>PV: image set, by digest
  Note over PV: user functional testing
  Note over DEV,P: 4. Rehearse
  CN->>H: turpin deploy rehearsal VERSION (production's, at the cycle's start)
  C-->>H: production's image set, by digest
  CN->>H: turpin deploy rehearsal SHA
  C-->>H: image set, by digest
  Note over H: technical tests and regression, test manager checks, owner judges passed
  Note over DEV,P: 5. Release
  CN->>CN: turpin release: gates, record
  CN->>RC: turpin promote: digests, record
  C-->>RC: image set, by digest
  RC-->>R: image set as VERSION-IMAGE, and VERSION-record
  CN-->>GH: tag vVERSION (the record), GitHub Release, bump main, name the milestone
  Note over DEV,P: 6. Deploy
  GH-->>CN: the record, from tag vVERSION
  CN->>P: turpin deploy production VERSION, the record
  R-->>P: image set, by digest
  Note over DEV,P: 7. Settle
  CN->>GH: settle the board from the record
```

1. **Develop.** The change is made and unit-tested in the development
   environment, and pushed to its branch, where CI runs the required checks.
2. **Build.** The builder builds a commit once and pushes `SHA-IMAGE`, payload
   inside, to candidates.
3. **Try and test.** The controller deploys the branch's commit from
   candidates to preview or test, for user functional testing.
4. **Rehearse.** A *cycle* is rehearsal between one release being made and the
   next; preview and test have none. A cycle first deploys production's current
   record to rehearsal (*production's level*), so the commit is rehearsed as an
   upgrade, then the commit ([§11](#11-on-the-host)). Rehearsal reads only
   candidates, so it pulls the record's digests from there: the bytes releases
   holds, since the copy keeps each digest and `prune` keeps every released
   one. Technical tests and regression run, the test manager checks the
   results, and the owner judges rehearsal passed.
5. **Release.** `turpin release` runs the release gates
   ([§9](#9-gates-and-checks)), asks the owner to confirm the version and makes
   the release ([§10](#10-the-release-and-its-record)). The copier copies each
   image by digest from candidates to releases, and each blob that releases
   lacks passes through the copier ([operations](#operations)).
6. **Deploy.** The controller reads the record from the tag, checks each digest
   against releases and sends the record to production's deployer, which pulls
   the images from releases by digest and runs the same steps.
7. **Settle.** The controller settles the board from the record
   ([§12](#12-settling)); a failure leaves the deploy standing, since it is
   past the deploy's [pivot](#errors-results-and-the-pivot), exit 3. On
   production, the releases the deploy took out are then recorded as
   [withdrawn](#valid-releases).
   `post-deploy` follows ([§9](#9-gates-and-checks)), then the production
   tag moves where the `post-deploy` check passed or the commit has none
   ([§9](#the-production-tag)).

## 3. OCI Registry integration

Images and their records are kept in Oracle Cloud Infrastructure Registry
(OCIR), Oracle's container registry; delphside/tile-lite-elite#554's runbook
sets it up. The first part describes the technology, as any client of it sees
it; the second, how Turpin uses it. The [components](#5-components) and
[commands](#6-commands) name the logins set out here.

### The registry technology

#### Oracle Cloud terms

- A *tenancy* is the Oracle Cloud account: every resource, user and policy
  belongs to one.
- A *namespace* is the tenancy's namespace string, which Oracle generates and
  which cannot be changed; it is also the tenancy's Object Storage namespace,
  and can differ from the tenancy's name. It is part of the registry address
  and of a user's registry login.
- A *compartment* is a folder of resources within a tenancy. A
  [policy](#identities-and-policies) statement grants access in one
  compartment and those under it, or in the whole tenancy. The tenancy is
  itself the *root compartment*, so `in tenancy` means the root and everything
  under it.
- An *OCID* (Oracle Cloud Identifier) is the unique identifier of one
  resource. A VM is an *instance*, and a
  [dynamic group](#identities-and-policies)'s rule matches instances by their
  own OCID, their compartment's or a tag.
- An *identity domain* holds users, groups and dynamic groups; a tenancy starts
  with one, the *Default domain*.

#### Images, tags and digests

A registry holds *repositories*, and a repository holds images. An image is a
*manifest*, a small JSON document listing the image's configuration and
layers, and the *blobs* it lists: the configuration and each layer, each named
by its SHA-256 hash. An image built for several platforms, or carrying
attestations such as build provenance, adds an *index*: it lists one manifest
per platform and, where the build adds attestations, one attestation manifest
per platform.

- The *image digest* (`sha256:9b1e…`) is the SHA-256 hash of the manifest, or
  of the index where there is one. Since the index names each manifest, and
  each manifest every blob, by its hash, the digest is a fingerprint of every
  byte in the image.
- A *tag* is a name for one digest within a repository. A push can move a tag to
  another image; a digest always names the same image. OCIR has no immutable
  repositories: it refuses `isImmutable` when a repository is created or
  updated, so any login that may push to a repository may move its tags.
- A *label* is a key and value in the configuration, set when the image is
  built. `org.opencontainers.image.revision` is the standard label for the
  source revision the image was built from.

#### The protocol

Every call is HTTPS to the registry's API, the Open Container Initiative's
[OCI Distribution Specification](https://github.com/opencontainers/distribution-spec),
which is the standardised form of the Docker Registry HTTP API v2. Docker,
[skopeo](https://github.com/containers/skopeo) and OCIR all speak it. The
specification leaves authentication out; OCIR uses Docker's
[token authentication](https://distribution.github.io/distribution/spec/auth/token/)
scheme. A call goes like this:

1. **Authenticate.** The registry answers a request without a token with 401,
   naming its token service. The client presents a login there
   ([identities](#identities-and-policies)). The token service asks the
   policy whether that identity may take the action (pull or push) on that
   repository, and if so returns a short-lived *bearer token* scoped to
   both. Every later request carries it.
2. **Read the manifest** by tag or digest.
3. **Move the blobs.** A pull fetches the blobs it lacks. A push or copy
   uploads those the target lacks; within one registry it can ask the registry
   to mount a blob from another repository rather than upload it again.
4. **Write the manifest** at the target's tag.

OCIR also has the *Artifacts API*, Oracle's own REST API for its registry,
which the `oci` CLI calls. It lists a repository's images and deletes one,
naming each by its OCID.

#### Identities and policies

Three kinds of Oracle identity reach the registry. Each ends in step 1's
bearer token:

| Identity | What it holds | How it gets the bearer token |
| --- | --- | --- |
| an Oracle user, with an auth token | the *auth token*: a long-lived password for the registry, made in the console | the client presents `NAMESPACE/USER`, the tenancy's namespace then the user's name (`NAMESPACE/DOMAIN/USER` for a user outside the Default domain), with the auth token as password |
| an Oracle user, with an API key | a key pair, whose private key never leaves its machine | the `oci` CLI signs a request with the key for a short-lived registry token, which the client then presents |
| an *instance principal* | nothing stored: the VM's own identity | the `oci` CLI on the VM asks for a short-lived registry token as the instance |

A *policy* is a list of statements, each granting one group of users, or one
*dynamic group* of instances, a level of access to the repositories a
condition picks out: `Allow group G to read repos in tenancy where
target.repo.name = 'R'`. `read` pulls; `use` also pushes; `manage` also
deletes. The registry refuses any action no statement grants.

**Neither API keeps a session.** The registry API exchanges the stored
credential for a short-lived bearer token, scoped to the repository and the
action, on each call (step 1 of [the protocol](#the-protocol)), and the
Artifacts API signs every request. So logging in only puts a credential in
place for those calls to use.

**An image is deleted through the Artifacts API.** OCIR's token service refuses
the registry API's delete scope with 400, so a delete is an Artifacts API call
naming the image by its OCID. That call is signed by an API key or an instance
principal; an auth token cannot make it.

### How Turpin uses the registry

#### Repositories and what they hold

Each application has two private repositories, `APP/candidates` and
`APP/releases`. The first diagram shows what each repository stores, each image
by its tag; the second, what one image is.

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart LR
  subgraph OCIR["OCI Registry"]
    subgraph CAND["Repository: tile-lite-elite/candidates"]
      subgraph S1["Image set: 3f2a9c1…"]
        C1S["<i>3f2a9c1…-server</i><br>[Image]<br>image digest sha256:9b1e…;<br>revision label 3f2a9c1…;<br>the payload at /turpin/"]
        C1W["<i>3f2a9c1…-web</i><br>[Image]<br>revision label 3f2a9c1…"]
      end
      subgraph S2["Image set: 8d04e7b…"]
        C2S["<i>8d04e7b…-server</i><br>[Image]"]
        C2W["<i>8d04e7b…-web</i><br>[Image]"]
      end
    end
    subgraph REL["Repository: tile-lite-elite/releases"]
      subgraph V1["Image set and record: release 0.10.2"]
        R1S["<i>0.10.2-server</i><br>[Image]<br>the same image digest,<br>sha256:9b1e…, and its blobs"]
        R1W["<i>0.10.2-web</i><br>[Image]<br>the same image digest as<br>3f2a9c1…-web, and its blobs"]
        R1R["<i>0.10.2-record</i><br>[Image: one layer, record.json]<br>version, commit 3f2a9c1…,<br>each image's digest"]
      end
    end
  end
  subgraph GH["GitHub: delphside/tile-lite-elite"]
    TAG["<i>v0.10.2</i><br>[git tag, annotated]<br>message: the same record"]
  end
  C1S -->|"copied by digest<br>(release copier)"| R1S
  C1W -->|"copied by digest<br>(release copier)"| R1W
  TAG --- R1R
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class C1S,C1W,C2S,C2W,R1S,R1W,R1R,TAG new
  style S1 stroke-dasharray: 5 5
  style S2 stroke-dasharray: 5 5
  style V1 stroke-dasharray: 5 5
```

Tile Lite Elite's repositories, with two commits built and one released. A
dashed box marks an image set. Dark Portal's are alike, with one image, `dp`,
in each set.

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart LR
  subgraph CAND["Repository: tile-lite-elite/candidates"]
    T1["<i>3f2a9c1…-server</i><br>[Tag]"]
    IX["<i>sha256:9b1e…</i><br>(used as the image digest)<br>[Index: JSON]<br>lists the manifests by digest"]
    M1["<i>sha256:5a07…</i><br>[Manifest: JSON]<br>linux/amd64"]
    M2["<i>sha256:e3c8…</i><br>[Manifest: JSON]<br>another platform, or the<br>attestation manifest"]
    CF1["<i>sha256:c4d2…</i><br>[Blob: JSON]<br>configuration: revision label 3f2a9c1…"]
    L1["<i>sha256:…, one per layer</i><br>[Blobs: tar]<br>layers: base, dependencies, application,<br>the payload at /turpin/"]
  end
  T1 -->|"names"| IX
  IX -->|"lists by digest"| M1
  IX -->|"lists by digest"| M2
  M1 -->|"lists by digest"| CF1
  M1 -->|"lists by digest"| L1
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  class T1,IX,M1,M2,CF1,L1 new
```

One image, `3f2a9c1…-server`, as candidates stores it
([images, tags and digests](#images-tags-and-digests)). The tag names an index,
whose digest is the image digest. The index lists one manifest per platform,
and an attestation manifest per platform where the build adds attestations,
and each manifest lists its configuration and layers by digest. An image built
for one platform with no attestation has no index: the tag names its manifest,
whose digest is then the image digest. The release copy
([operations](#operations)) writes the index, every manifest and every blob to
releases under the tag `0.10.2-server`, so both tags name `sha256:9b1e…`.

The *commit SHA* (`3f2a9c1…`, 40 characters in full) is git's SHA-1 hash of
the source commit. Each image carries it in its
`org.opencontainers.image.revision` label, and a candidate's tag starts with
it, so the image says which commit it was built from. The
[digest](#images-tags-and-digests) then makes sure the image deployed is the
image built, unchanged.

For each commit the image set is built once: one image for each name in the
profile's `images` (Tile Lite Elite's `server` and `web`, Dark Portal's `dp`).
Each image's tag is `SHA-IMAGE` in candidates (the commit's SHA, then the
image's name from the profile) and `VERSION-IMAGE` in releases. An image set is
the images whose tags share the SHA or the version; the registry stores each
image on its own.

The release *record* ([§10](#10-the-release-and-its-record)) is what ties a
release's images together: the version, the commit and each image's digest,
stored as a one-layer image, `VERSION-record`, beside the images and as the
message of the release's git tag. A production deploy starts from the record
and pulls each image it names by digest.

- **`APP/candidates`** holds the image set of every commit built and not yet
  pruned. The builder writes it; preview, test and rehearsal
  ([roles](#application-environments)) deploy from it, and `prune` removes
  from it.
- **`APP/releases`** holds every release: its image set and its record. The
  release copier writes it, copying each image from candidates by digest, so
  production runs the bytes rehearsal ran; production deploys from it alone.
  A deploy with `--unrecorded` ([flags](#flags-that-set-a-gate-aside)) is the
  exception: it copies a commit's image set, as `SHA-IMAGE`, without a record.

**A release is never overwritten** (#117's G9, delphside/tile-lite-elite#545
R7). OCIR [cannot hold a tag in place](#images-tags-and-digests), so three
things do it between them:

- **The policy**: only the releasers' group writes releases
  ([policy](#policy)).
- **The adapter**: promoting refuses to write a version tag or a
  `VERSION-record` that releases already holds with other contents
  ([the registry adapter](#the-registry-adapter)).
- **Pulling by digest**: every production deploy pulls the digests the record
  names ([§10](#10-the-release-and-its-record)), so a moved tag changes nothing
  that runs.

One image of the set, the profile's `payload_image`, carries the payload at
`/turpin/`: what each host runs to deploy the image set
([§11](#11-on-the-host)), its deploy steps, hooks,
[joined files](#8-profile-and-hooks) such as the compose file, and host files.
It holds nothing secret; secrets stay in each host's `.env`.

- `turpin build` assembles it into `<worktree>/.turpin-payload/` and exports
  `TURPIN_PAYLOAD_DIR`; the Dockerfile copies it to `/turpin/` in the
  `payload_image`.
- Steps and libraries come from the `programme` submodule at the commit the
  built commit pins (the running tool's own without one), read with
  `git archive` and recorded as `tool.programme`; hooks and files from the
  application.
- Its `profile.json` is the commit's profile cut to the keys a host reads
  ([§8](#8-profile-and-hooks)), so an edit to any other key, a board key among them,
  changes nothing the image carries.
- A move of an application's `programme` pin changes what the payload carries only
  through the files `payload.py` copies: `scripts/deliver/payload/` and the three
  libraries `common.sh`, `toml.sh` and `toml.awk` of `scripts/deliver/lib/`. They are
  named once, in the board's `shipping.py`, which `payload.py` reads. An application
  whose image carries the payload sets `[ships].carries_payload = true`; the board
  then counts a pin move as reaching the image only where one of those files differs
  between the old pin and the new one, in every command (`paths` judges the staged
  move, for the pre-commit hook), whatever `[ships].non_shipping` says of the path
  `programme`; where the submodule cannot say, it ships. Without the key the pin is a
  path like any other and `non_shipping` decides it.
- The same key judges an edit to the profile file, `app-profile.toml`: it counts as
  reaching the image only where the profile cut to the keys a host reads
  (`HOST_READS`, the cut `profile.json` is made of) differs, as parsed data, between
  the two commits, in every command as for the pin. A profile that cannot be read or
  parsed at either commit ships. An edit to board keys alone ships nothing. Without
  the key the profile is a path like any other.
- Joined files come from the payload, never a working tree; an environment may
  name its own (Tile Lite Elite's preview joins `docker-compose.preview.yml`,
  `Caddyfile.preview`).

#### Operations

**Turpin reaches the registry through one port**, whose operations are in
Turpin's own terms, the types of the [domain model](#domain-model), and name no
tool, protocol or tag form:

| Operation | Takes | Gives | Used for |
| --- | --- | --- | --- |
| ensure a component's credentials | a `Component` | its credentials in place ([logins](#logins)) | every other operation, under that component's credentials |
| make a login | a `Component`, a user and a token | the component's registry login, made | `turpin login`, on the component's machine; the token is not kept |
| find an image by digest or tag | a `Repository`, and a `Build`'s or a release's image or a `Digest` | the `Image`, or *absent* | digest and labels; only *absent* allows a build |
| list versions | a `Repository` | the commits built in candidates, or the `Version`s in releases | resolving a short SHA; the candidates `prune` considers (`list` reads git tags) |
| store a build | a commit and the profile's image names | the `Build` | `turpin build`: the `build` hook writes each image as an OCI image layout ([§8](#8-profile-and-hooks)), and each layout is pushed as `SHA-IMAGE`; the image digest is the layout's index or manifest digest, the one the registry stores |
| read a release's record | a `Version` | its `ReleaseRecord`, or *absent* | a resumed `turpin release` |
| promote to releases | a `Build`, with a `Version` and its `ReleaseRecord`, or with neither for `--unrecorded` | the image set and record in releases | the release copy: every image by digest, then `VERSION-record` |
| remove a candidate | one image of a `Build`, the `Digest` it was chosen at, the digests to keep and the tags this prune removes | removed, or left where the tag has moved, the tag is gone or the image is shared | `prune`, on the builder |

*Absent* is an answer, not an error: the registry says the image or record is
not there, which is told apart from its being unreachable. An error reaches
Turpin as one of the three types of
[docs/1.10](../../../../docs/1.10-development-standards.md#what-a-scripts-exit-status-means),
as a user meets it, with no registry address or repository on screen or in the
log:

| Type | What it is | Exit, where it stops the run | The message says |
| --- | --- | --- | --- |
| *business* | the input is wrong: a request the port implementation refuses on validation (a value that fails its form, from an argument or the version file; a short SHA resolving to no build or to several; the keep list; no overwrite), or a correct answer that something the operation needed is not there | 1 | which input to fix; the value is in `violations`, the thing in `metadata` |
| *technical* | authorisation refused, a network failure, a timeout, a missing tool or a setting missing or malformed. A *blip* (a network error, a timeout, HTTP 429 or 5xx) is retried, and is reported once retries run out, having kept failing (over `ssh`, retried only where safe: [interruption](#interruption)); a *fundamental* one (the rest) is never retried. | 75 for a blip, 2 for a fundamental one | for a blip, to try again later; for a fundamental one, the next step: `turpin login COMPONENT`, the policy, installing the tool or the setting to fix |
| *unexpected* | any error the code did not expect: an Oracle reply that is invalid, a tool's output not in its format, or anything else not foreseen; usually a defect, Turpin's or a vendor's | 70 | that it was not expected, to raise as an issue; the cause is in the log |

A usage error (64) and an interruption (130) are outside the three types
([exit statuses](#errors-results-and-the-pivot)). Before a command's
[pivot](#errors-results-and-the-pivot) every error stops the run; after it, the
run carries on and exits 3.

Every deploy pulls by digest with `docker pull`, in the payload's steps
([§11](#11-on-the-host)), outside the port.

**The port's shapes.** An image is named by a build's image (commit and name),
a release's image (version and name) or a `Digest`; found by a digest, its
`name` is empty. *List versions* gives the full SHAs built in candidates, or
the `Version`s in releases, sorted, and passes over any tag not of the
[tag forms](#the-registry-adapter). *Store a build* takes the commit and the path of each image's layout.
*Promote* takes both repositories, the `Build`, and the `Version` and
`ReleaseRecord` or neither, and gives the digests, the record and the tags it
wrote and found already there. *Remove a candidate* takes the `Build`, the
image's name, the keep list and the tags this prune removes, and gives
`removed`, `tag-moved`, `already-gone` or `shared`. The port resolves a short
SHA from *list versions* (at least 7 characters, git's default abbreviation).

**The image digest is the SHA-256 of the manifest or index `skopeo inspect
--raw` writes**, hashed byte for byte as read, since `skopeo` writes the stored
bytes unchanged; a digest asked for is checked against it, and a reply with
another digest is invalid. This rule is checked on rehearsal's real registry. An image's labels are read from its
configuration, and for an index from its first platform image, never an
attestation manifest; a label the image lacks reads as empty.

The release copy skips each blob that releases already holds, and downloads
and uploads the rest through the copier's machine. Before downloading a blob,
`skopeo` asks to mount it from any repository that its Linux user's cache
records as holding it, and a download is what records candidates there. So a
first copy moves every blob that releases lacks through the copier, and only a
resumed copy may mount the blobs it has already read.

#### The registry adapter

**The `OCIR` adapter implements the registry port in three layers**, after
Cockburn's ports and adapters, where the port is only the interface. The
adapter is an anti-corruption layer (Evans, *Domain-Driven Design*), and its
bottom layer is a Gateway (Fowler, *Patterns of Enterprise Application
Architecture*) for each of Oracle's two APIs. Each layer calls only the one
below it, with one exception: the translators sit beside the middle layer, and
only it uses them. Only the bottom layer knows a tool's syntax; it pushes what
the `build` hook writes ([§8](#8-profile-and-hooks)).

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart TB
  CMD["<i>commands</i><br>[Component: Python]<br>build, release, deploy, status, list,<br>prune, login, promote, remove"]
  PORT["<i>registry port</i><br>[Component: Python]<br>the interface: the operations,<br>in the domain model's types"]
  subgraph OCIRA["Component: OCIR adapter"]
    TOP["<i>port implementation</i><br>[Component: Python]<br>each operation: the switches<br>and the rules"]
    MID["<i>Oracle calls</i><br>[Component: Python]<br>one typed function per call:<br>log in, inspect manifest, list tags,<br>copy image, push, pull, find image,<br>get image, delete image"]
    TRN["<i>translators</i><br>[Component: Python]<br>OCIDs, image references,<br>manifests and indexes, Oracle errors"]
    RAPI["<i>registry API</i><br>[Component: Python, skopeo]<br>auth files, invocation, errors"]
    AAPI["<i>Artifacts API</i><br>[Component: Python, OCI CLI]<br>API key, instance principal,<br>JSON envelope and paging"]
  end
  REG["<i>OCI Registry</i><br>[Software System]"]
  CMD -->|"calls the operations"| PORT
  PORT -->|"implemented by"| TOP
  TOP -->|"Oracle calls"| MID
  MID <-->|"domain types to and from Oracle data"| TRN
  MID -->|"registry API call, typed arguments"| RAPI
  MID -->|"Artifacts API call, typed arguments"| AAPI
  RAPI -->|"[registry v2, HTTPS]"| REG
  AAPI -->|"[Artifacts API, HTTPS]"| REG
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class CMD,PORT,TOP,MID,TRN,RAPI,AAPI new
  class REG unchanged
```

| Layer | Module | Holds |
| --- | --- | --- |
| port | `registry/port.py` | the interface: the [operations](#operations), in the [domain model](#domain-model)'s types, and the three [error types](#operations) |
| top: port implementation | `registry/ocir/adapter.py` | each operation as Oracle calls, with the switches (every platform, digests preserved, on the release copy) and the rules: refuse to write a version tag or `VERSION-record` that releases already holds with other contents, since OCIR has [no immutable repositories](#images-tags-and-digests) (a same-digest copy is a no-op); refuse to remove a digest in the request's keep list; the tag forms `SHA-IMAGE`, `VERSION-IMAGE` and `VERSION-record` |
| middle: Oracle calls | `registry/ocir/calls.py` | one thin function per Oracle call used, returning domain types built through the translators; it meets Oracle's business errors ([validation and errors](#validation-and-errors)) |
| beside the middle: reasons | `registry/ocir/reasons.py` | the reasons of domain `oracle` that name a tool's failure; an Oracle error code is made upper snake case, not listed |
| beside the middle: translators | `registry/ocir/translate.py` | Oracle's data types, each to and from the domain model ([translators](#translators)) |
| bottom: the APIs | `registry/ocir/api.py` | one function per API, taking the call's name and typed arguments: the registry API through `skopeo`, and the Artifacts API through the `oci` CLI. Each alone maps a call to its tool's subcommand, flags and auth file or configuration; holds each component's credential (an auth file; an API key's configuration; an instance principal); reads its tool's output format (the `oci` CLI's JSON envelope, `data`, and paging by `opc-next-page`; a `skopeo` or `docker` auth file); logs each call's duration; and meets the technical errors, retrying the transient ones, with `--no-retry` on every `oci` call ([validation and errors](#validation-and-errors)) |

The Oracle calls, and what the bottom layer runs for each:

| Oracle call | API | Bottom layer runs |
| --- | --- | --- |
| log in | registry, Artifacts | `skopeo login --authfile`, or a check that the auth file holds a login; `docker login` for the builder where an environment on its machine shares its login; a check that the API key's configuration or the instance principal is there |
| inspect manifest | registry | `skopeo inspect` |
| list tags | registry | `skopeo list-tags` |
| copy image, every platform, digests preserved | registry | `skopeo copy --all --preserve-digests` |
| push | registry | `skopeo copy` from an OCI layout: the record's; or, for a build, `skopeo copy --all --preserve-digests oci:DIR` from each layout the `build` hook wrote, which holds one image, to the tag `SHA-IMAGE` |
| pull | registry | `skopeo copy` to an OCI layout (the record) |
| find image by repository and digest | Artifacts | `oci artifacts container image list --no-retry --lifecycle-state AVAILABLE`, in the compartment `TURPIN_OCI_COMPARTMENT` names ([the registry address](#the-registry-address)), giving the image's OCID; a listing's items are summaries and carry no tags |
| get image | Artifacts | `oci artifacts container image get --no-retry`, by the OCID, giving the image's `versions`, its tags |
| delete image | Artifacts | `oci artifacts container image delete --no-retry`, by the OCID |

How the port implementation uses them:

| Operation | Oracle calls | Credential |
| --- | --- | --- |
| ensure a component's credentials | log in ([logins](#logins)) | the component's ([identities](#identities)) |
| find an image, list versions, read a record | inspect manifest; list tags; pull `VERSION-record` | the component's `skopeo` login |
| store a build | push each image's layout; inspect manifest for each digest | the builder's |
| promote to releases | inspect manifest of each target; copy image; push the record | the copier's |
| remove a candidate | first, the keep list: a digest in it is refused, with no call; then inspect manifest, that the tag still names the chosen digest; find image by repository and digest, get it for its tags, and that it carries the chosen tag and no tag outside this prune's; delete image | the builder's [removal credential](#logins) |

**The rules apply as follows.**

- No overwrite covers every tag a promotion writes, `SHA-IMAGE` of an
  `--unrecorded` copy included. Each target in releases is inspected before any
  write, so a refusal writes nothing, and again as it is written. The record is
  compared by digest, and is built reproducibly (one uncompressed layer, no
  timestamps), so the same record is the same digest and another is refused.
- A promotion checks that each source digest is in candidates before it writes;
  one missing is a business error naming the digest.
- A remove finds the image by digest, gets it for its tags, and deletes it only
  if every tag the image carries is in the request's set of tags this prune
  removes. Another tag means the image is shared with a commit that is kept, so
  it is left, as `shared` with no error, the other tags in the run log. A tag no
  longer there is `already-gone`. A reply with several images for the digest, or
  an image with no list of tags or without the chosen tag, is invalid, so
  nothing is deleted on it. A compartment that lists no image after the tag
  check passed is a setting fault, a fundamental technical error naming
  `TURPIN_OCI_COMPARTMENT`. A build that pushes the same digest under a new tag
  between the get and the delete loses that tag with it; the window is narrow,
  since the builder runs both, and only a candidate is lost, which the next
  build of that commit makes again.

A test replaces a bottom-layer function with a stub, with `unittest`. Another
registry would be a second adapter behind the same port, reusing the
registry-API function where it can; only `OCIR` is built.

**A candidate is removed through the Artifacts API**
([identities and policies](#identities-and-policies)), under the builder's
`manage repos` on candidates ([policy](#policy)), once the owner's proof by
hand ([§14](#14-moving-tile-lite-elite-to-it)) has shown it works under that
policy.

##### Translators

The translators turn Oracle's data types into the domain model's and back, so
no layer above the middle sees Oracle's formats:

| Translator | Handles |
| --- | --- |
| OCID | parsing one, and checking its kind (`containerimage`), not its region, which a registry host and an OCID name differently; never logged |
| image reference | a repository, a tag or a digest, to and from `REGISTRY/NAMESPACE/REPO:TAG@sha256:…` |
| manifest or index | the media types; the platform manifests and attestation manifests an index lists; the digest that is the image digest |
| Oracle error | the error envelope (`code`, `message`, HTTP status), as the [error type](#operations) it names |

##### Validation and errors

**Each layer finds its own errors**, and keeps their [type](#operations):

| Layer | Finds | Reports |
| --- | --- | --- |
| top: port implementation | business errors on validation: each value's form (from an argument or the version file), before any call; the request's rules ([the registry adapter](#the-registry-adapter)), the keep list and no overwrite of a version tag or `VERSION-record`, before any write, since no overwrite needs an inspect of releases. It wraps whatever comes from below with the operation's context (which image, which step), keeping its type. | business errors; a remove left where the tag has moved, which is no error; what comes from below, wrapped |
| middle: Oracle calls | through the translators, Oracle's answers: a manifest unknown; a delete answered `NotAuthorizedOrNotFound` (below); a reply that arrives whole but is invalid (an unknown media type, a missing field, a digest other than the one asked for, an OCID of the wrong kind). Its calls are well formed, since the top has validated them | *absent* for a manifest unknown on a read; a business error where the operation needed the thing; a technical error for a delete answered `NotAuthorizedOrNotFound`; an unexpected error for an invalid reply |
| bottom: the APIs | technical errors: authorisation, the network, a timeout, a missing tool; and output not in the tool's format at all (not JSON, no envelope). It retries a blip (below) | technical errors; an unexpected error for output not in its format |

So business errors come from the top (validation) and the middle (not found);
technical errors from the bottom, and from the middle for a delete answered
`NotAuthorizedOrNotFound`; and unexpected errors from the middle (an invalid
reply) or the bottom (output not in its format). A setting missing or malformed
is a fundamental technical error wherever it is read
([§8](#8-profile-and-hooks)).

**A domain type checks its own form where the value is made**: a `Digest` is
`sha256:` and 64 hexadecimal characters, a `Version` is semver, a `Build`'s
`commit` is a full 40-character hexadecimal SHA, and a `Repository`'s `kind`
is candidates or releases. The top's validation is of the request as a whole.
A value that fails its form is refused before any call, with each bad value in
its result's `violations`:

| From | Type | Exit | The message names |
| --- | --- | --- | --- |
| an argument or the version file | *business* | 1 | the argument or the file |
| a field of a request sent to `turpin-host`, or to `turpin` on any machine ([§6](#6-commands)) | *unexpected* | 70 | the field |

The second row is unexpected because `turpin` wrote the request from values it
had already checked; the side that receives the request finds the bad field. Of
the four forms, an argument carries only a version or a commit. A bad digest
read anywhere else is unexpected, found where the `Digest` is made:

- in a registry reply, by the middle layer;
- in a record, by `record_of_tag` in `gitrepo.py`;
- in a host's state, by `hosts.py`.

A bad version or commit read anywhere but an argument or the version file is
unexpected in the same way. A repository's kind is set by the code.

A short SHA is resolved to a full one by *list versions* before it reaches a
`Build`, and one that resolves to no build or to several is a business error
then.

**An error is raised where it is found and translated once.** The top raises
its own business errors; an error from a registry call goes layer by layer:

1. The bottom layer raises one API error, whose result has domain `oracle`:
   its `reason` is Oracle's error code in upper snake case where there is one,
   else the tool's failure, such as `TIMEOUT`, and its `metadata` the tool, the
   call, the exit status, the HTTP status where it can tell it, the attempts it
   made and the tool's error text, with the registry address, namespace and
   OCIDs removed.
2. The middle layer, through the Oracle-error translator, turns Oracle's answer
   into *absent*, a business error or an unexpected error, and passes a
   technical error on, each of domain `turpin` and raised `from` the API error,
   whose result is its `cause`, for the log.
3. The port implementation adds the operation's context (which image, which
   step) to the result's `metadata`, keeping its type and `reason`.
4. The commands give each type its exit status and message
   ([operations](#operations),
   [exit statuses](#errors-results-and-the-pivot)). For a fundamental
   technical error from a login, the message also says that a new auth token
   can take a few minutes to start working (observed 2026-11-12).

**Every error the bottom layer raises is technical, a blip or a fundamental
one**, including an image unknown (reason `MANIFEST_UNKNOWN` or
`NAME_UNKNOWN`), apart from output not in the tool's format, which is
unexpected. The middle layer reads the reason and the HTTP status to give the
verdict: *absent*, a business error, or an unexpected error for a failure with
no known meaning (a reason `TOOL_FAILED`, or a status 400, 409 or 422). The
bottom layer reads the `oci` CLI's error envelope (`code`, `status`), since it
needs the status to retry; the translators classify its result.

**The bottom layer retries a blip**, after a network error or a timeout, HTTP
429 or 5xx, in a call that is safe to repeat, since only it sees the status:

- reads, an `oci-*` login's token command ([logins](#logins)) among them;
- a login, since a login made again replaces the last;
- copy and push, since the same digest again is a no-op;
- delete, under the rule below.

It logs each retry. A fundamental technical error is never retried, and
retries run out as a technical error, a blip that kept failing. The number of
attempts, the backoff and the call's timeout are in
[§13](#13-non-functional-design). Every `oci` call carries `--no-retry`,
since the CLI otherwise retries on its own, so this rule is the only one.
`skopeo` reports no HTTP status, and it does not reliably exit 2 for an image
missing from a remote registry (`skopeo(1)`), so the bottom layer reads the
status from `skopeo`'s error text and never takes exit 2 as absence.

**A delete answered `NotAuthorizedOrNotFound` is a fundamental technical
error, naming the builder's policy.** Oracle's API answers a missing image and
a missing right alike, with HTTP 404, so the answer could be business (the
image is gone) or technical (the policy). The image was there when `prune`
chose it, and only this builder removes candidates, so the policy is the
likelier cause and the one the owner can act on. The middle layer finds it.
The exception is a delete whose earlier attempt in this run timed out or got
a 5xx: the middle layer finds the image by digest again, and finding nothing
counts as removed.

**A failure part way leaves nothing half-written that a rerun trips on:**

- **Promote**: every image is written first and the record last, so a failure
  part way leaves no record, and a resumed release copies only what is missing
  ([§10](#10-the-release-and-its-record)'s reruns).
- **Remove**: a failure between the check and the delete leaves the image, and
  the next `prune` tries again.

##### Where each operation runs

**Promote and remove run on another component's machine**, under its
credentials: `turpin release` and `turpin deploy --unrecorded` send
`turpin promote` to the copier's machine, and `prune` sends `turpin remove` to
the builder's, each with a request, as `turpin build` is passed on
([§6](#6-commands)). Each runs the same adapter there, so every layer is in one
place; promote inspects each target in releases at the moment it writes it.
`prune` puts the digests releases holds in the remove request as its keep list,
so the builder needs no read on releases.

**On an environment's host, `lib/registry.sh` holds only the deployer's
login**: the `docker login` a pull uses, made for the deployer's credential
kind ([logins](#logins)), and a failed login or pull reported as a technical
error, with its next step. The host reaches the registry by `docker pull` alone
([§11](#11-on-the-host)).

#### Identities

Each component has its own identity, with the least access
[the privileges](#privileges) set out:

| Component | Tile Lite Elite | Dark Portal |
| --- | --- | --- |
| controller | Oracle user `tle-controller`, group `tle-controllers`, auth token; `docker-config` | Oracle user `dp-controller`, group `dp-controllers`, auth token; `docker-config` |
| builder | Oracle user `tle-builder`, group `tle-builders`, auth token; `docker-config`; and its [removal credential](#logins), an API key | the non-production VM, instance principal; `oci-instance-principal` |
| release copier | Oracle user `tle-releaser`, group `tle-releasers`, auth token; `docker-config` | Linux user `dp-release` on the non-production VM, holding Oracle user `dp-releaser`'s API key (never leaves it); `oci-api-key` |
| preview deployer | the laptop's `preview` environment, which uses the builder's `docker` login ([the one shared login](#logins)); `docker-config` | none |
| rehearsal, production hosts | instance principal, dynamic groups `tle-nonprod` (rehearsal) and `tle-prod` (production); `oci-instance-principal` | instance principal; `oci-instance-principal` |

The Oracle users have no console password. Each cell that names an identity
ends with the component's [credential kind](#logins).

#### Policy

One per application; Tile Lite Elite's:

```text
Allow group tle-controllers to read repos in tenancy where target.repo.name = 'tile-lite-elite/candidates'
Allow group tle-controllers to read repos in tenancy where target.repo.name = 'tile-lite-elite/releases'
Allow group tle-builders to manage repos in tenancy where target.repo.name = 'tile-lite-elite/candidates'
Allow group tle-releasers to read repos in tenancy where target.repo.name = 'tile-lite-elite/candidates'
Allow group tle-releasers to manage repos in tenancy where target.repo.name = 'tile-lite-elite/releases'
Allow dynamic-group tle-nonprod to read repos in tenancy where target.repo.name = 'tile-lite-elite/candidates'
Allow dynamic-group tle-prod to read repos in tenancy where target.repo.name = 'tile-lite-elite/releases'
```

The controller's credential writes nothing; the builder's `manage` on candidates
is what deletes them, so `prune` deletes on the builder. The build credential
cannot write releases, and production reads releases only.
So production runs a release that was made from a rehearsed commit. Two flags
go round that ([§6](#6-commands)): `--unrecorded` deploys a SHA with no
record; `--skip-rehearsal` releases a commit rehearsal has not passed.

Dark Portal's statements are `in compartment COMPARTMENT`; `dp-controllers`
reads both repositories, and its non-production dynamic group manages candidates, as
its builder runs there.

#### Logins

**The credential kinds are the [`OCIR` adapter](#the-registry-adapter)'s**,
named for the vendor, and a component's `login` in the profile names its kind
([domain model](#domain-model)).
Docker's credential store holds the login.

| Credential kind | How the login is made |
| --- | --- |
| `docker-config` | a login made once by `turpin login COMPONENT`, the auth token typed at a hidden prompt; a `skopeo` user's file is checked when the component's credentials are ensured and `turpin login` named if it holds no login for the registry; a `docker` user's is the machine user's own |
| `oci-instance-principal` | runs the machine's `TURPIN_OCI_TOKEN_CMD`, a command printing a short-lived token, then logs in as `TURPIN_REGISTRY_USER` with it |
| `oci-api-key` | the same with the API key: `OCI_CLI_KEY_FILE` or `OCI_CLI_CONFIG_FILE`, or `~/.oci/config` |

The `oci-*` kinds write a short-lived token into the login the component uses:
the machine user's `docker` login, or the component's auth file.

**The builder's removal credential**, a `Credential` of form API key or
instance principal ([domain model](#domain-model)), signs its Artifacts API
calls: its instance principal where its credential kind is
`oci-instance-principal` (Dark Portal's), and otherwise an API key of the
builder's Oracle user, configured in `~/.oci/config` (or
`OCI_CLI_CONFIG_FILE`) with its private key in `~/.oci/` (Tile Lite Elite's,
beside its auth token).

**One login per component.** `skopeo` takes its login from the auth file
`REGISTRY_AUTH_FILE` names, so a component that only calls `skopeo` has a file
of its own, `~/.config/turpin/auth/APP/COMPONENT.json` (`TURPIN_CONFIG_DIR`
moves `~/.config/turpin`), in a 0700 directory with the file 0600, both set on
every use:

| Component | Calls | Login |
| --- | --- | --- |
| controller | `skopeo` reads | `controller.json` |
| release copier | `skopeo` copy and record push | `copier.json` |
| builder | `skopeo` reads and pushes in `build`, and reads in the removal `prune` sends | `builder.json` |
| deployer | `docker` pull | the machine user's `docker` login |

`docker` keeps the machine user's login in `~/.docker`, with the user's contexts
and `buildx` builders (the Buildx builder a hook's OCI output needs, as
[the builder's dependencies](#the-components) say, is one of them), so the tool
never sets `DOCKER_CONFIG`, and each deployer's pull uses that login as it
always did. The tool sets `REGISTRY_AUTH_FILE` only, before a `skopeo` call.

**The one shared login.** On Tile Lite Elite's laptop the builder and the
`preview` deployer are the same machine user, so they share its `docker` login,
Oracle user `tle-builder`'s. That is safe: it is one user's login on one
machine, and the builder's access (read and write candidates) is a superset of
preview's (read candidates). The VMs' deployers have users of their own, with
instance principals; on Dark Portal's non-production VM the builder and the
test and rehearsal deployers share one too, the instance's own identity. An
environment is on the builder's machine when its `ssh` alias is the builder's
`on` value, matched by name.

`turpin login COMPONENT` makes the login, on the component's machine and with
the token on standard input only: `controller` and `copier` run `skopeo login
--authfile` for their file; `builder` does that for `builder.json`, and also
`docker login` for the machine user where an environment on its machine pulls
with that login ([the one shared login](#logins)); for a builder or copier on
another machine, `turpin login` passes itself on there by `ssh`. An
environment runs `turpin-host login`, a `docker login` for its machine user,
except one on the builder's machine (preview on the laptop), which refuses and
names `turpin login builder`: it shares the builder's login.

The controller's kind is `[turpin].login`; the builder's,
`[turpin.build].login`; the copier's, `[turpin.release].copy_login`; a
deployer's, its environment's `login`; each defaults to `docker-config`. An
`oci-*` kind makes a `docker` user's login with `docker login` and a
`skopeo` user's with `skopeo login --authfile`. A refusal by the registry (an
expired or revoked token, or a missing right) names `turpin login` and the
component (`builder` for an environment on the builder's machine). The
controller makes its login on its first registry read, so a command that reads
none, a local preview deploy, needs none. Both applications use
`docker-config` for the controller.

**An `oci-*` login the port makes (the controller's, builder's or copier's)
is renewed by age, since its token expires.** The token lasts an hour (the
registry's token endpoint gives `expires_in: 3600`), and
`OCI_LOGIN_RENEW_AFTER` in `settings.py` is half of that, so a build that
outlasts the hour still pushes. The login:

- is made when the component's credentials are ensured;
- has its age checked:
  - at the start of each registry operation;
  - before each image's calls in an operation over several images, such as a
    build's pushes or a release's copies, so each image's calls start with
    at least half the token's life;
  - before a build's inspect, since the push before it can be long;
- is made again at an age check once it is `OCI_LOGIN_RENEW_AFTER` old, its
  age counting from when the renewal started, as its token is no newer;
- where its renewal fails, gives the error a failed first login gives, with
  the operation and, where it has them, the image and step it stopped at.

**The controller, builder and copier run the token command without a shell**:
Turpin splits `TURPIN_OCI_TOKEN_CMD` into words and adds `--no-retry` where its
first word is `oci`, while a host's `turpin-host` runs it through `bash -c` and
adds nothing. A command that needs a pipe is given through `bash -c`, with its
own `--no-retry`, so it runs alike in both. On `oci` 3.95.1 `--query` does not
reach into `raw-request`'s data, so an instance principal's token is taken with
`jq`, as Dark Portal's hosts do (#339 *Turpin: renew an oci login before the
push*):

```bash
TURPIN_OCI_TOKEN_CMD="bash -c 'oci raw-request --auth instance_principal --http-method GET --target-uri https://REGISTRY/20180419/docker/token --no-retry | jq -er .data.token'"
```

A deployer pulls with `docker`, outside the port: its `oci-*` login is made at
each deploy, before its pull, and `turpin login` makes the shared `docker`
login.

#### The registry address

The registry address carries the tenancy's namespace, so it is never in a
repository or profile: each component reads `TURPIN_REGISTRY` from
`~/.config/turpin/APP.env` (controller, builder, copier) or the host's `.env`
(`/var/lib/turpin/APP/ENV/.env`, a deployer; [§11](#11-on-the-host)); a
builder or copier on another machine reads its own user's `APP.env`. A host's
`.env` is read as text, never sourced, for `TURPIN_REGISTRY`,
`TURPIN_OCI_TOKEN_CMD`, `TURPIN_REGISTRY_USER`, `OCI_CLI_AUTH`,
`OCI_CLI_KEY_FILE` and `OCI_CLI_CONFIG_FILE`, so `oci-instance-principal` works
over non-interactive `ssh`, which carries no environment.
`~/.config/turpin/APP.env` holds `KEY=value` lines, which `turpin` reads as text
and `turpin-host` checks line by line, then sources; the builder's also holds
`TURPIN_OCI_COMPARTMENT`, the OCID of the compartment holding candidates, for a
removal.

## 4. GitHub integration

GitHub holds the code and tracks each delivery. The first part describes the
technology; the second, how Turpin uses it.

### The GitHub technology

#### Interfaces

GitHub is reached two ways, and one has two forms:

- `git` speaks git's own protocol, over SSH or HTTPS, to the repository
  itself: commits, branches and tags. It knows nothing of issues or Releases.
- Everything else (issues, milestones, Releases, workflow runs, commit statuses,
  the board) is GitHub's web API, which comes in two forms. The REST API has one
  URL per kind of thing (`repos/R/issues/N`) and suits single reads and writes.
  The GraphQL API is one endpoint taking a query that names exactly the fields
  wanted across linked objects. Both read an organisation's custom issue fields;
  only GraphQL sets them.
- `gh`, the GitHub CLI, is a client for both: `gh api` sends a REST or
  GraphQL request with `gh`'s stored login, and `gh release create` wraps
  REST calls.

#### Credentials

- **The API** takes a token, whose permissions are set when it is made: a
  fine-grained token names each permission, such as Contents or Issues, read
  or read and write.
- **`gh`** stores its login's token, so a program that calls GitHub through
  `gh` holds none of its own.
- **git** takes the user's own git credential, an SSH key or a token.
- **A ruleset** on a branch can refuse a push, and lets through those it names
  for bypass, such as an administrator.

### How Turpin uses GitHub

#### The board model

Every rule about issues, milestones and `Refs` is the board model's, in
`scripts/board/`, and every GitHub API call goes through it: **the board model
is the GitHub adapter**, and `turpin` keeps no GitHub code of its own. So the
lifecycle's checks and gates share one code and one logic: `board-check.py`
before a release, this tool's gates at it, `settle` after it. `turpin`, in
Python too, imports the model's `release` module and calls it in-process, and
keeps only what is about images, hosts and git. `board-release.py` is a thin
command-line entry point over the same module, with no logic of its own, for
use by hand and for its tests. The board model runs in the
controller, under the [credentials](#credentials-used) set out below.

Release and settle assume the programme's board: issue types
(projects, with sub-issues as work packages), the `Route` and `Project State`
fields and `Delivers #N` and `Refs #N` in commits; field names are the board model's. Build,
deploy and rollback use none. An application without it sets the milestone gate
aside through `[release].overridable`; settle reports its board steps as not
done (exit 3).

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart LR
  CTL["<i>controller</i><br>[Component: Python]<br>turpin release, deploy, settle"]
  subgraph MODEL["Container: board model"]
    RL["<i>release.py</i><br>[Component: Python]<br>gate, checks, name, settle, publish"]
    M["<i>model.py</i><br>[Component]<br>classify: work package, parent, ..."]
    MS["<i>milestone.py</i><br>[Component]<br>planned, delivered, shipped"]
    RF["<i>refs.py, repo.py</i><br>[Component]<br>trailers in a range, reverts"]
    SRC["<i>sources.py</i><br>[Component]<br>GitHub reads and writes"]
  end
  GH["<i>GitHub</i><br>[Software System]<br>issues, milestones, the board"]
  CTL -->|"GateRequest, the record<br>[Python call]"| RL
  RL -->|"GateResult, what is left<br>[return value]"| CTL
  RL -->|unchanged| M
  RL --> MS
  RL --> RF
  RL --> SRC
  SRC -->|"[GraphQL and REST, through gh]"| GH
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class CTL new
  class RL,MS,RF,SRC changed
  class M,GH unchanged
```

| Function | Rule it holds | Answers |
| --- | --- | --- |
| `gate(request)` | the tests-passed and milestone gates: the planned release, `Delivers` and `Refs` in the range, the files that ship, reverts, the work-package classification | passed or refused, with each finding and note; what the release carries, which goes into the record |
| `settle(record, announcement, tag)` | [§12](#12-settling)'s table | does the table, skipping what is done; returns what is left, with a reason where the issues could not be read |
| `name_plan(plan, version)` | step 7 of [§10](#10-the-release-and-its-record) | renames the planned release to the version |
| `checks(sha, required)` | the `ci-passed` gate's read | each `required_checks` check's conclusion on the commit, from the one source `[release.verdict]` names (`verdict.py`): for `actions`, the jobs of each workflow's newest run of the named event on a branch or tag the profile's patterns match, at its latest attempt, and where one job name has several results (a matrix, two workflows) the worst stands: a failure, then pending, then success; for `status`, the newest status of each context set by the login `poster` names (a CI runner the application runs itself). Only those count: a pull request's run tests the commit merged into its base, not the commit |
| `publish(tag, notes_start_tag, retrospective, version, commit)` | step 5 of [§10](#10-the-release-and-its-record), and `--skip-rehearsal`'s issue | the GitHub Release, and the retrospective issue, each skipped where it exists; `notes_start_tag` is none for a first release, and `version` and `commit` go with `retrospective` |

The gate's request is a [`GateRequest`](#domain-model); it holds no records.
`settle` takes this release's own record. The model reads the earlier
releases' records from their tags' messages in git, so it never touches the
registry.

`turpin` turns each answer into its exit status
([docs/1.10](../../../../docs/1.10-development-standards.md#what-a-scripts-exit-status-means));
a read that cannot be made, or a setting missing or malformed, raises and is
never read as refused or as empty:

| Condition | Exit |
| --- | --- |
| a `GateResult` that refuses | 1 |
| a read of the board or git that cannot be made | 75 for a blip, 2 for a fundamental one |
| a setting missing or malformed ([§8](#8-profile-and-hooks)) | 2 |
| work left undone in `settle`, `name_plan` or `publish`, named | 3, after the [pivot](#errors-results-and-the-pivot) |
| a crash, or anything else unexpected | 70 |

`turpin` catches the board model's `ProfileError`, otherwise unexpected (70),
and exits 2. The board model's `Unavailable` (`sources.py`) carries `transient`,
true for a connection error, a timeout, 429 or a 5xx, which `turpin` maps to 75,
and otherwise 2; the model sets it from a timeout, or from `gh`'s or `git`'s text
naming HTTP 429 or 5xx, a rate limit, a timeout, or a connection or name-resolution
failure (`gh`'s `error connecting to HOST`, `check your internet connection`, `Could not
resolve host`). It does not take ssh's `Could not resolve hostname`, a host name wrong in a
configuration, so name resolution is transient for `gh` only. The board model starts each `gh` and `git` it runs in a process
group of its own (`start_new_session`), so a Ctrl+C reaches `turpin` alone
([interruption](#interruption)). Its third change is `sources.refuse_new_calls`,
which `run_detached` checks before it starts a `gh` or `git`: `turpin settle`
sets it while it holds a Ctrl+C, so the action under way finishes and none is
started after it. All three are changes to the board model, which is
otherwise reused. Around the call, it redirects the board model's standard error
to the run log, so the operator sees one message. It also holds a Ctrl+C until
the call returns, because `subprocess.run` kills its child on one, and then stops
with exit 130, before the pivot or after it, as [interruption](#interruption) says.

**The revert rule** ([the milestone gate](#the-milestone-gate)) is in
`repo.py`, so `board-check.py`'s pre-flight counts reverts as the gate does.

#### Calls

The issue reads (`fetch`, `issues_in_full`) take GraphQL where the token allows
it and fall back to REST where GraphQL is refused, as it is to a cloud session's
token. Workflow runs, commit statuses, milestones, comments, an issue found by
title and Releases are REST always, and the `Project State` write is GraphQL
only (`setIssueFieldValue`), so settle needs a GraphQL-capable token: where
GraphQL is refused it leaves that step, and the comment after it, undone and
exits 3. A read that neither answers refuses, never reads as empty. The
repository is `TURPIN_GH_REPO` or the origin URL's.

| Call | Through | Used for |
| --- | --- | --- |
| every open issue, with type, parent, sub-issues, `Route` and `Project State`, plus the issues the commits name, open or closed | GraphQL; REST where refused | the milestone and tests-passed gates, carries |
| the workflow runs on a commit and their jobs, or its commit statuses | REST | the `required_checks` gate |
| milestones: find, open, rename, close; an issue's milestone set or cleared | REST | step 7, settle |
| an issue's comments: read, add; close as completed | REST | settle |
| `Project State` set to Post-deployment | GraphQL only | settle |
| an issue found by title, raised | REST | the retrospective issue |
| a Release found by tag, created with notes from the previous release tag | REST | the GitHub Release |

#### Credentials used

- **API**: the controller's `gh` login, the owner's; the tool keeps none.
  Fine-grained permissions: Contents read and write (the Release), Issues read
  and write (milestones, comments, close), Checks read, Metadata read,
  organisation issue fields read and write (`Project State`).
- **git**: the tag `vVERSION` and the bump to `main` go by git, with the
  controller's git credential, the owner's, which bypasses `main`'s ruleset
  (admin bypass) for the bump. The builder's fetch uses the machine's git
  login. The forced push of `deployed/production`
  ([§9](#the-production-tag)) needs no change on GitHub: the only rulesets are
  branch rulesets, listed in
  [docs/1.6](../../../../docs/1.6-github-project-board.md) and Tile Lite
  Elite's [3.1.2](https://github.com/delphside/programme/blob/main/applications/tile-lite-elite/3.1.2-artefacts.md)
  (checked 2026-12-11 on tile-lite-elite, programme, dark-portal,
  infrastructure and advent-of-code, organisation rulesets included). Where
  the owner adds a tag ruleset, it allows `refs/tags/deployed/*` to be
  updated and `refs/tags/withdrawn/*` ([§9](#valid-releases)) to be made and
  deleted.

## 5. Components

Each component's responsibility and commands are in the
[overview](#overview); its logins are in [§3](#3-oci-registry-integration)
and [§4](#4-github-integration).

### The components

For each component: where it runs, its local dependencies, who starts it
(*reached by*), what it calls (*reaches*) and the credentials it holds. What
each command may do with those credentials is [§6's privileges](#privileges).
Every component also needs the tools its registry login needs
([§3](#3-oci-registry-integration)), and every machine `host-install` installs
on needs `flock`. Common tools are named only; the others are described under
[Dependencies](#dependencies) and [Technologies](#technologies).

- **Controller.**
  - Runs where the owner works, with a route to every other component.
  - Local dependencies: `turpin` in a checkout of the application, whose
    `programme/` submodule carries it, and which the owner runs it from; a run
    typed at a shell acts on that checkout
    ([which checkout](#which-checkout)); Python 3.11 or later; git, `gh`,
    `ssh`; the board model; `skopeo`; Docker, for a preview `--local` deploy;
    `turpin-host`, with Bash, awk and `jq`, where an environment is on its
    machine; the application's `release-check`, `post-deploy` and `bump`
    hooks.
  - Reached by the owner, at a shell.
  - Reaches GitHub (git, and the board model's API calls), OCI Registry (reads),
    and by `ssh` the builder, the release copier and every environment's host
    on another machine.
  - Credentials: its own `skopeo` registry login; the owner's `gh` login, which
    the board model uses; the owner's git login; an `ssh` key for each machine
    it reaches.
- **Builder.**
  - Runs where there is enough memory and processor to build the application.
  - Local dependencies: `turpin` on the `PATH`, with `TURPIN_REPO` naming a
    checkout of the application, both set where a non-interactive `ssh`
    session, and any timer that starts a build (Dark Portal's), read them
    ([which checkout](#which-checkout));
    Python 3.11 or later; git; `skopeo`; the OCI CLI, for `turpin remove`;
    the application's `build` hook, with the tools its hook needs, such as
    Docker or Buildx. A hook that writes OCI output needs a Buildx builder
    named `turpin` with the `docker-container` driver, since the plain
    `docker` driver cannot export OCI; the user's default builder is left as
    it is.
  - Reached by the controller by `ssh`, the owner at a shell, and a timer where
    the application has one.
  - Reaches GitHub (git fetch), OCI Registry (push and read candidates) and
    Oracle's Artifacts API (remove candidates).
  - Credentials: its own `skopeo` registry login, which pushes; the machine
    user's `docker` login, where an environment on its machine pulls with it
    ([the one shared login](#logins)); its [removal credential](#logins); the
    machine's git login.
- **Release copier.**
  - Runs on the host the profile's `copy_on` names, with a registry login of
    its own. Tile Lite Elite's is Oracle user `tle-releaser`, on the
    controller's machine; Dark Portal also gives it a Linux user, `dp-release`,
    on the non-production VM.
  - Local dependencies: `turpin` on the `PATH`, from a checkout of the
    application, with `TURPIN_REPO` set where a non-interactive `ssh` session
    reads it; Python 3.11 or later; `skopeo`.
  - Reached by the controller, by `ssh` where it is on another machine.
  - Reaches OCI Registry (read candidates, write releases).
  - Credentials: its own `skopeo` registry login.
- **Deployer.**
  - Runs on the host of the environment it changes, as its deploy user.
  - Local dependencies: `turpin-host`; bash, awk, `jq`; Docker, with
    `docker compose` for a `service` workload; the payload's deploy steps,
    which run the application's `pre-deploy`, `save-state`, `migrate`,
    `smoke` and `restore-state` hooks, while `turpin-host env` runs its
    `env-*` hooks; the `sudo` rule *root-ops* ([privileges](#privileges));
    for `turpin env`, `turpin` in a checkout of the application, which the
    owner runs it from, as a run typed at a shell
    ([which checkout](#which-checkout)), and Python 3.11 or later.
  - Reached by the controller, by `ssh` where it is on another machine, and by
    the owner on the host, for `turpin env`.
  - Reaches OCI Registry (pull candidates, or releases for production).
  - Credentials: the machine user's `docker` login: an instance principal on a
    VM, the builder's on the laptop for preview.
  - Holds: the environment's `.env`, which holds what differs per environment,
    and its [state folder](#11-on-the-host).

#### Dependencies

- **Board model** (`scripts/board/`, Python): an existing programme tool,
  reused here and imported by the controller from the same `programme/`
  checkout ([the board model](#the-board-model)).
- **skopeo**: the registry API's client for the controller, builder and release
  copier ([Technologies](#technologies)).
- **OCI CLI**: the Artifacts API's client for the builder's removals, and the
  token source of the `oci-*` credential kinds ([logins](#logins)).
- **Application hooks**: the application's own scripts in `turpin/hooks/`,
  which the tool calls at fixed points to build, check, migrate and smoke-test
  that application ([§8](#8-profile-and-hooks)). The controller and builder run
  theirs from the checkout, at the commit being built or shipped (`bump` at
  `main`'s tip); the deployer runs its hooks from the payload.

### Scripts and their dependencies

**`turpin` is a Python package behind a short entry script.**
`scripts/deliver/turpin` calls `turpinlib`'s front end, which reads the
subcommand and calls that command's module. It uses the standard library only
([docs/1.10](../../../../docs/1.10-development-standards.md#each-languages-standard-and-checks)),
reading the profile with `tomllib` (hence Python 3.11 or later; 3.11.4 for the tar extraction filter the payload uses) and JSON with
`json`, and calls GitHub through the board model, in-process.

| Module, in `scripts/deliver/turpinlib/` | Holds |
| --- | --- |
| `cli.py` | the front end: arguments, the [flags that set a gate aside](#flags-that-set-a-gate-aside), a `Result`'s exit status and log line |
| `model.py` | the [domain model](#domain-model), `Result` and the `ProgrammeError` classes included |
| `profile.py` | `app-profile.toml` at a commit or in the working tree, as a `Profile` |
| `runlog.py` | the run log, and the gates each command expects to run |
| `gates.py` | the [§9](#9-gates-and-checks) gates that are not the board model's |
| `hooks.py` | running the application's hooks, with their environment and exit 75 |
| `deployed.py` | the production tag's message, its run-log events, its warning and the message of an interruption ([§9](#the-production-tag)) |
| `validity.py` | which releases are valid: those a commit contains or leaves out, those a change of production takes out, and the tag that records a withdrawn one ([§9](#valid-releases)) |
| `gitrepo.py` | fetching, the release tags and the ancestry gates read, the tag a release pushes, the move of the production tag ([§9](#the-production-tag)), the bump of `main`; `record_of_tag`, which calls the board model's `repo.tag_record`, the one parser of a record ([§10](#10-the-release-and-its-record)) |
| `hosts.py` | `turpin-host`, on this machine or by `ssh`: the requests, and `Deployed` from `status`; it logs each call's duration, maps `ssh`'s 255 for itself and for `remote.py`, and retries `ssh`'s blips where a retry is safe ([interruption](#interruption)) |
| `remote.py` | a `turpin` command on another component's machine, by `ssh`: `build`, `promote`, `remove` and `login` passed on (the calling side); and, on the called side, reading its request, the end of its input as the caller's interruption, and the data a login reads |
| `layout.py` | the labels of each platform image in an OCI layout the `build` hook wrote, read before any push |
| `oci.py` | what the OCI image format fixes (the label keys, an attestation manifest, a layout's first entry), shared by `layout.py` and the registry adapter's translators |
| `settings.py` | the client's product settings: the retry limit and backoff, shared by registry calls and `ssh` calls, and the timeout of each ([§13](#13-non-functional-design)); and the names of the environment variables `turpin` reads between its own calls: `TURPIN_CALLED`, `TURPIN_ON_BUILD_HOST`, and `TURPIN_BIN`, the program a call to `turpin` runs (default: the entry script beside `turpinlib`) |
| `payload.py` | assembling the payload and its `profile.json` |
| `board.py` | the board model's `release` module, imported from `scripts/board/`; before calling it, sets what `board-release.py`'s `_environment()` sets: `BOARD_REPOSITORY` from `TURPIN_GH_REPO` or the origin URL, and `PROGRAMME_CONFIG` where it is unset; `calling`, which turns what the model raises into a result and holds a Ctrl+C until the call returns; `no_new_calls`, which `settle` runs inside, so a held Ctrl+C lets the action under way finish and starts no other |
| `registry/` | the registry port and the `OCIR` adapter ([the registry adapter](#the-registry-adapter)); `connect.py`, the one place a command makes the port for a component's credentials |
| `commands/` | one module per command: `build`, `deploy` (and `rollback`), `release`, `settle`, `status`, `list`, `prune`, `promote`, `remove`, `login`, `host_install`, `env`, `withdraw` |

`turpin-host` is one Bash script whose front end calls each subcommand's
function (`cmd_deploy`, `cmd_status` and so on). It and the payload source
`scripts/deliver/lib/`: `common.sh` (run log, gates, hooks, errors), `toml.sh`
with `toml.awk` (a TOML profile `turpin-host env` is given) and `registry.sh`
(the [deployer's registry login](#where-each-operation-runs)). The run log and
the gate list are in both languages, because a host's deploy steps run the
*every deploy* gates of [§9](#9-gates-and-checks) themselves: `runlog.py`
serves `turpin`'s commands, and `common.sh` those of `turpin-host` and the
payload.
The deploy steps a host runs are in the payload (`scripts/deliver/payload/`,
[§11](#11-on-the-host)).

What each script imports, sources, runs or calls: the tool's own scripts, the
application's profile and hooks and the external tools
([Technologies](#technologies)). The diagram takes no C4 view: each box is a
file or a folder.

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart TB
  DLV["<i>turpin</i><br>[Script: Python]<br>entry point"]
  PKG["<i>turpinlib/</i><br>[Library: Python]<br>front end, a module per command,<br>model, registry port and adapter"]
  DH["<i>turpin-host</i><br>[Script: Bash]<br>one action from a request"]
  LIB["<i>lib/</i><br>[Library: Bash, awk]<br>common.sh: run log, gates, hooks<br>toml.sh, toml.awk: a TOML profile<br>registry.sh: the deployer's login"]
  PAY["<i>payload/</i><br>[Scripts: Bash]<br>deploy, rollback, steps.sh:<br>a host's deploy steps"]
  BR["<i>release.py</i><br>[Library: Python]<br>the board model"]
  subgraph APP["the application"]
    PROF["<i>app-profile.toml</i>"]
    HOOKS["<i>turpin/hooks/</i>"]
  end
  subgraph EXT["external tools"]
    SKO["<i>skopeo</i>"]
    OCIX["<i>oci</i>"]
    DOCK["<i>docker</i>"]
    GITX["<i>git</i>"]
    GHX["<i>gh</i>"]
    SSHX["<i>ssh</i>"]
  end
  DLV -->|imports| PKG
  PKG -->|reads, tomllib| PROF
  PKG -->|registry API| SKO
  PKG -->|Artifacts API| OCIX
  PKG -->|imports: gate, checks,<br>next, settle, publish| BR
  BR -->|REST, GraphQL| GHX
  PKG -->|tag, bump, fetch| GITX
  PKG -->|turpin-host on another<br>machine; passes on build| SSHX
  SSHX -->|runs| DH
  PKG -->|turpin-host on<br>the same machine| DH
  PKG -->|build, release-check,<br>post-deploy, bump| HOOKS
  PKG -->|copies into the payload image| PAY
  PKG -->|image inspect, for --local| DOCK
  DH -->|sources| LIB
  LIB -->|reads, for env| PROF
  LIB -->|login| DOCK
  LIB -->|token, for an oci-* kind| OCIX
  PAY -->|sources, payload copy| LIB
  DH -->|env-create, env-destroy| HOOKS
  DH -->|starts| PAY
  DH -->|pull by digest| DOCK
  PAY -->|pre-deploy, save-state, migrate,<br>smoke, restore-state| HOOKS
  PAY -->|compose up, down: service only| DOCK
  PAY -->|sudo root-ops| DH
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class DLV,PKG,DH,LIB,PAY,HOOKS new
  class PROF,BR changed
  class SKO,OCIX,DOCK,GITX,GHX,SSHX unchanged
```

**Tests**: `unittest` for `turpinlib`, each bottom-layer registry function and
each external call replaced by a stub; Bats for `turpin-host` and the payload,
with stub tools.

### Technologies

Where each runs is in the two deployment views.

| Technology | What it is | Used for |
| --- | --- | --- |
| [Python 3](https://www.python.org/), 3.11.4 or later | the language of the client and of the reused board model; its standard library reads TOML (`tomllib`) and JSON | `turpin`, on the controller, the builder, the copier and any host where `turpin env` runs; the board model's gates, checks, next, settle and publish ([§4](#the-board-model)) |
| [bash](https://www.gnu.org/software/bash/), [jq](https://jqlang.org/), [awk](https://www.gnu.org/software/gawk/manual/) | the shell `turpin-host` and the payload are written in; a command-line JSON processor; a text-processing language | `turpin-host` and the payload; their requests, state and records; a TOML profile given to `turpin-host env` (`toml.awk`) |
| [skopeo](https://github.com/containers/skopeo) | a command-line tool that inspects and copies images in a registry without pulling them or running a Docker daemon | registry API reads, the release copy, the record ([§3](#3-oci-registry-integration)) |
| [Docker](https://docs.docker.com/), [Compose](https://docs.docker.com/compose/), [Buildx](https://docs.docker.com/build/) | the container engine; its multi-container runner; its builder, which can build several architectures in one run | pull by digest and run; Compose for a `service` workload only; the default `build` hook |
| [git](https://git-scm.com/) | version control | worktrees, the payload archive, tag, bump |
| [GitHub CLI](https://cli.github.com/) (`gh`) | GitHub's command-line client, which also calls its REST and GraphQL APIs | every GitHub call, made through the board model ([§4](#4-github-integration)) |
| [OpenSSH](https://www.openssh.com/) | remote commands | `turpin-host` calls |
| [flock](https://man7.org/linux/man-pages/man1/flock.1.html), [sudo](https://www.sudo.ws/), [systemd](https://systemd.io/) | a file lock; running one command as root; Linux's service manager | the deploy lock; `root-ops`; units ([§11](#11-on-the-host)) |
| [OCI CLI](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/cliconcepts.htm) (`oci`) | Oracle Cloud's command-line client | the Artifacts API, for a removal; the registry token for `oci-instance-principal` and `oci-api-key` ([§3](#3-oci-registry-integration)) |
| [unittest](https://docs.python.org/3/library/unittest.html), [Bats](https://github.com/bats-core/bats-core) | Python's test framework; a test framework for Bash | the tool's tests, in development and CI |

### Layout

In the programme repository:

| Path | What |
| --- | --- |
| `scripts/deliver/turpin` | the client's entry point |
| `scripts/deliver/turpinlib/` | the client ([modules](#scripts-and-their-dependencies)) |
| `scripts/deliver/turpin-host` | the host command, installed by `host-install` |
| `scripts/deliver/lib/` | `turpin-host`'s and the payload's libraries: run log, gate list, a TOML profile, the deployer's registry login |
| `scripts/deliver/payload/` | deploy and rollback steps for the payload image |
| `scripts/tests/test_turpin_*.py`, `scripts/tests/turpin-*.bats` | tests: the client's; `turpin-host`'s and the payload's |
| `scripts/board/` | the board model, reused, which is the GitHub adapter: `release.py` the module the client imports, `board-release.py` a thin command-line entry point over it, `sources.py` its GitHub calls; the board reads tags with `tag_prefix` as releases and `history_prefixes` as history |
| docs/1.1, 1.2, 1.10 | 1.1: the tool's row. 1.2: *Making a release, then deploying it*, and §1.0, which states that a release is "a commit on `main`" (delphside/tile-lite-elite#545 R5). 1.10: none; docs/1.10 owns the error scheme, which Turpin follows ([§6](#errors-results-and-the-pivot)) |

## 6. Commands

Every command writes a run log naming each gate it ran, and refuses if one in
its list did not. A gate run on a host is reported to `turpin` as one line on
standard error, `@gate NAME RESULT` (`passed`, `refused` or `set-aside`), which
`hosts.py` copies into the controller's run log and leaves out of what the
operator sees.

### Errors, results and the pivot

**Turpin follows the error scheme of
[docs/1.10](../../../../docs/1.10-development-standards.md#what-a-scripts-exit-status-means)**:
the three types, the severities, the exit statuses and the result object. What
is Turpin's own is below.

| Exit | Meaning in Turpin |
| --- | --- |
| 0 | done; a warning, such as a check's failure, is in the log |
| 1 | stopped: a gate refused, or a business error ([§3](#operations)) |
| 2 | stopped: a fundamental technical error, naming its next step |
| 75 | stopped: a blip whose retries ran out, or `--wait` at its limit; try again later |
| 70 | stopped: an unexpected error, to raise as an issue; never read as refused |
| 3 | done with errors: a step after the command's pivot failed, named with the command that reruns it |
| 64 | stopped: a usage error, the message naming the bad flag or missing argument; `cli.py` replaces `argparse`'s own exit 2 |
| 130 | interrupted ([interruption](#interruption)) |

**Each command that changes something names its pivot**, the step after which
it is not undone (the saga pattern's pivot transaction). Before the pivot, an
error is fatal: the run stops, undoes what it changed and exits by the error's
type. After it, an error is logged at severity *error*, the run carries on
with the steps that do not need the one that failed, and it exits 3, the
message naming the command that reruns what failed.

| Command | Pivot | Before it | After it |
| --- | --- | --- | --- |
| `deploy` | step 10 ([§11](#11-on-the-host)), once `smoke` has passed: one write of `state.json` moves `current` and `previous` and marks the state `finished`, after writing `current.env`. `compose up` from `pending` (a `jobs` workload's check of its images instead) comes before it, so a `smoke` failure still restores | a failure from `save-state` on restores `current`, the last finished deploy; one earlier has changed nothing that runs | the host's prune of images and folders, which the next deploy repeats; on production, `settle` ([§12](#12-settling)), rerun by `turpin settle VERSION`; on production, the record of each [withdrawn](#valid-releases) release, a warning on failure; `post-deploy`, a check, whose failure is a warning; on production, the move of the production tag, a warning on failure ([§9](#the-production-tag)); the run folder's `state` write ([The run folder](#the-run-folder)) |
| `rollback` | the write that ends it ([§11](#11-on-the-host)): at step 5, after writing `current.env`, one write of `state.json` makes `previous` current, clears `pending` and `target` and marks the state `restored`; at the end of a restore it runs, one write clears `pending` and `target`, keeps `current` and marks the state `restored`, or marks a first deploy's `failed, no previous deploy` | its earlier steps are not undone, an exception to [docs/1.10](../../../../docs/1.10-development-standards.md#when-an-error-stops-the-run)'s rule: a failure leaves `changing: rollback STEP`, which `turpin rollback` resumes at STEP, except: `restore-state`'s exit 1 undoes step 1's write by writing the state back and ends `refused`; a failed restore ends `failed: the restore did not complete`; a failure of step 1's write of `state` leaves the state as found | the run folder's `state` write at the pivot, from a state that holds jobs off to one that lets jobs run ([The run folder](#the-run-folder)); on production, the record of each [withdrawn](#valid-releases) release, then the move of the production tag, a warning on failure ([§9](#the-production-tag)) |
| `release` | the push of the tag `vVERSION` ([§10](#10-the-release-and-its-record), step 4), where the version is spent | the images and `VERSION-record` already copied stay in releases, which nothing deletes from, for the rerun to reuse | the GitHub Release, the bump of `main` and the renaming of the milestone, rerun by `turpin release`, which resumes |
| `settle` | none: each action skips what is done, so a rerun retries only what failed | a failure before any action, such as the record unread, stops, exit by type | each failed action an error, the others carried on, rerun by `turpin settle VERSION` |
| `prune` | none: each delete is independent of the others | a failure while choosing (a host's state or the registry unread) stops, exit by type, nothing removed | each failed delete an error, the others carried on, rerun by `turpin prune` |
| `list` with no ENV | none: it changes nothing, and each environment's read is independent of the others | a failure reading the release tags stops, exit by type | each environment whose host cannot be read an error, listed after the releases with the others, rerun by `turpin list`, or `turpin status ENV` for one |

Every other command stops at its first error, exit by its type.

**Every result is docs/1.10's result object**, a [`Result`](#domain-model):
each error and warning in the run log, and the output of
`turpin-host status --json`, whose `metadata` holds the status. Turpin's
results have domain `turpin`; a registry error's `cause` has domain `oracle`
([validation and errors](#validation-and-errors)). Each `reason` is a member of
one enumeration in `model.py`, so it is unique in its domain. A `message` holds
no tool's text and no registry address, namespace or OCID: the tool's text,
with those removed, is in the cause's `metadata`.

#### Interruption

**An *interruption* is a Ctrl+C to the `turpin` the operator runs**, on
whichever machine. How `turpin` sets up each child:

- it starts each child (an `ssh`, a tool, a hook) in a process group of its
  own, so a SIGINT reaches `turpin` alone;
- a call that reads data (`turpin-host login` and `allowlist`, and
  `turpin login` passed on; `env` reads its secrets at a terminal prompt, not
  from its input) gets that data, then the *closing line*
  `# turpin: end`, which the call removes before use; without that line it
  changes nothing and exits 75;
- every other call it makes to `turpin-host`, or to `turpin` on any machine (the
  *called side*), gets its request, or an empty line where it has none, as one
  line on standard input, which `turpin` holds open for the call's life.

On the host, `turpin-host` owns that input. It reads the request line, then
starts a watcher that reads on to the end of input and there writes
`interrupted.PID` in the state folder ([§11](#11-on-the-host)). The file is
keyed by process ID, not by `request_id`, since a repeat shares its
`request_id` with a request that may still be running, and two requests to one
environment can run at once, one waiting for the lock.
The deploy's steps look for their own file before each step and while they wait:
the lock is taken in waits of one second (`flock -w 1`), and a hook's *not yet*
is retried, each with a look between. A rollback looks only while it waits for
the lock (item 3 below). On exit, by a trap, `turpin-host` stops its watcher and
removes its file; a file left by a killed request is never read, since only its
own request looks for it. Every hook runs with its input from `/dev/null`.

Then, on a Ctrl+C:

1. A tool, a hook or a data-reading call already running runs to its end,
   within its time limit, however often Ctrl+C is pressed.
   `subprocess.run` kills its child on a Ctrl+C, so `turpin` holds one for the
   length of every `git` call it makes and each board-model call (one mechanism,
   `board.held_interrupt`), and raises the interruption once the call has
   returned. The release tag's push is such a call: it is spent if and only if
   `origin` holds the tag, which `turpin` asks of `origin` after an
   interruption, and its message says which. A Ctrl+C while the production tag
   moves names `git ls-remote …` to show where the tag is
   ([§9](#the-production-tag)).
2. `turpin` closes the input of each call that has one held open.
3. The called side reads the end of its input as the interruption at its next
   step or while it waits (the lock, a hook's *not yet*). `turpin-host rollback`
   reads the interruption only until it holds the lock. Once it holds the lock,
   it runs to its end, since one stopped part-way is left to be run again: it
   exits as it would have, and `turpin` exits by its result, its message saying
   the interruption came after the rollback began, except, on production,
   where the error is also one whose outcome is unseen
   ([§9](#when-the-tag-stays), *The host call's outcome unseen*).
4. `turpin`, and each called side that read the interruption, starts no further
   step of the command's work. Each one:
   - before the command's pivot, undoes what changed, as for an error;
   - after it, leaves the remaining steps for the rerun it names;
   - in `settle` or `prune`, which have no pivot, leaves each action done or
     not done, for a rerun that retries what is not done;
   - in any other command with no pivot, has its message say which steps are
     done and what to run next.
   - A call into the board model counts as one step: it is held to its end
     (item 1). `settle`'s actions are each a `gh` call the model makes, and none
     is started once a Ctrl+C is held, so the action under way finishes and the
     rest are left for the rerun (S90); every action is safe to run again.
5. A called side that read the interruption exits 130, which comes back over
   the `ssh` connection, still open. Once every call has returned, `turpin`
   exits 130, except where a call's own outcome decides the exit. Then the
   exit is:
   - 130 all the same, for the reads of production's state that
     [Valid releases](#valid-releases) names;
   - the error's, where a call ends in an error: the host's own, an `ssh` error
     that is not retried, or a blip whose retries run out;
   - the host's result, for a rollback that held the lock (step 3);
   - the retry's result, for any call made with retry (the retried calls are
     listed in *A blip over `ssh`*) whose connection then drops. Only `deploy`
     and `rollback` carry a request ID, which a retry keeps; the others are
     safe to repeat as they are;
   - 130, for a repeat that ends in the host's interruption, the first
     attempt's outcome being unseen;
   - the refusal's own exit, for a repeat that ends in a refusal, the first
     attempt's outcome being unseen.

   Where a repeat ends so, `deploy` and `rollback` say so in the message: a
   repeat's interruption says the call may have reached the host, and a
   repeat's error, unless it is an `ssh` failure whose outcome is already
   unseen, adds the *earlier-attempt note*, that an earlier attempt may have
   reached the host. Every other repeated call keeps its error's message.

   [§9](#when-the-tag-stays) gives the production tag's case for each, and
   what the message of an unseen outcome never says.

`turpin`'s message names the rerun and, for a command with a pivot, says
whether its change is live; for a rollback that held the lock, the message is
step 3's.

**A dropped connection** ends a call's input too, so a called side whose input
is held open stops as for an interruption, and a data-reading call finds its
closing line missing and changes nothing. `turpin-host` ignores SIGPIPE and
SIGHUP, and takes a failed write to `turpin` as the end of its input, so it
reaches its next step after a dropped connection.

`turpin` maps `ssh`'s 255 by the error text `ssh` prints, as
[docs/1.10](../../../../docs/1.10-development-standards.md#what-a-scripts-exit-status-means)
requires every child's status to be mapped:

| `ssh`'s error text | Type | Exit | The message names |
| --- | --- | --- | --- |
| `Permission denied` | fundamental | 2 | the `ssh` key to load into the agent |
| `Host key verification failed` | fundamental | 2 | the host's entry in `known_hosts` to fix |
| `Could not resolve hostname` | fundamental | 2 | the host alias to fix in the `ssh` configuration |
| `Connection timed out`, `Connection refused`, `Connection reset`, `Broken pipe`, `Connection closed` | blip | 75 | where the call stopped |
| anything else | unexpected | 70 | the text, in the run log, to raise as an issue |

**A blip over `ssh` is retried where a retry is safe**, with
[§13](#13-non-functional-design)'s attempts and waits. The connection may have
dropped after the call changed something, so each call is made safe to repeat or
is not retried:

- **`turpin-host deploy` and `rollback` are *idempotent receivers*** (Enterprise
  Integration Patterns). Each request carries a `request_id`, which `turpin`
  sets once per command and keeps across its retries, and the host answers a
  repeat from its record of the last request, so a request takes effect at most
  once ([§11](#11-on-the-host), *The last request*).
- **A call that changes nothing, or is safe to repeat as it is, is retried**:
  `turpin-host status --json`, with or without `--resync`; a login, which
  overwrites; `allowlist`, which merges; `host-install`'s install, which
  installs or updates; and `turpin promote` and `remove`, which repeat as
  [§3](#operations)'s registry calls do.
- **`turpin build` on the builder is not retried**, since the build gate
  ([§9](#9-gates-and-checks)) refuses a commit whose images are already pushed;
  its message names the run log on the builder, which says whether they were.

A retry repeats only the call over `ssh`, never the controller's gates. Once
retries run out, or for `build`, `turpin` exits 75, its message naming where the
call stopped: `turpin status ENV` for an environment's host, and the run log on
the builder's or copier's machine for a call there.

`turpin-host env` runs on its own host, called by `turpin env` there, so it has
no connection to drop.

### The commands

`ENV` is a profile environment, `REF` a commit or version, `GATE` a
[§9](#9-gates-and-checks) gate, `COMPONENT` `controller`, `builder`,
`copier` or an `ENV`. The `turpin-host` commands are called by `turpin` (over
`ssh`, or directly on the same machine), or, as `root-ops`, by the payload steps
through `sudo`. `turpin promote` and `remove` are called by `turpin` on the
copier's or builder's machine in the same way, as `turpin build` is passed on.
`turpin-host deploy` and `rollback`, and `turpin promote` and `remove`, take a
JSON request on standard input.

| Command | Component | Called by | What | Privileges |
| --- | --- | --- | --- | --- |
| `turpin build [REF] [--local]` | builder | owner; timer; controller by `ssh` | builds REF (default `HEAD`) once, pushes to candidates; non-interactive. The `build` hook writes each image as an OCI image layout ([§8](#8-profile-and-hooks); the default runs `docker buildx bake` with OCI output per target), and the [registry adapter](#the-registry-adapter) pushes it, once its labels `org.opencontainers.image.revision` (SHA), `.version` (from the version file) and `.created`, which the hook sets, are checked; prints digests (an index digest for a multi-arch build). `--local` (preview only): the hook, given `TURPIN_LOCAL=1`, loads the images into local Docker (the default with `--load`), no push; identified by image id and revision label, not `RepoDigests` | builder: its `skopeo` login (read and push candidates), the machine's git login (fetch) |
| `turpin deploy ENV REF [--wait[=MIN]] [--check] [--set-aside GATE REASON] [--unrecorded REASON] [--off-level REASON] [--downgrade REASON]` | controller | owner | preview, test, rehearsal: REF is a SHA (full or short; ambiguous refuses) or version, resolved to candidates' digests. Production: a version with a record | controller: its `skopeo` login (read), the owner's `ssh` key and on production the owner's git login (the production tag and the `withdrawn/` tags). Deployer: the machine user's `docker` login (pull candidates, or releases for production); the deploy user and *root-ops* |
| `turpin release [--expect VERSION] [--commit REF] [--emergency REASON] [--skip-rehearsal REASON] [--plan PLAN] [--set-aside GATE REASON] [--confirm N=REASON]... [--check]` | controller; `turpin promote` on the copier | owner | releases the commit rehearsal runs; `--commit REF` names another commit instead, as `--skip-rehearsal` needs. Shows version (from the version file at that commit), commit, digests, last passing rehearsal deploy; the owner types the version to confirm (`--expect` if non-interactive), and, without `--expect`, gives a reason for each difference between the plan and the commits that may stand (`--confirm N=REASON`, repeatable, gives it without a terminal). `--plan PLAN` names the planned release where several are open. Gates [§9](#9-gates-and-checks), steps [§10](#10-the-release-and-its-record) | controller: its `skopeo` login (read), the owner's `gh` login (through the board model), the owner's git login (push `main`, by admin bypass, and the tag), the owner's `ssh` key to the copier's machine. Copier: its `skopeo` login (write releases) |
| `turpin settle VERSION` | controller | owner | the board to what the record says shipped ([§12](#12-settling)); safe to rerun | controller: the owner's `gh` login, through the board model |
| `turpin rollback ENV` | controller | owner | `turpin-host rollback`: ENV's previous deploy ([§11](#11-on-the-host)) | controller: the owner's `ssh` key, and on production the owner's git login (the production tag and the `withdrawn/` tags). Deployer: as for `deploy` |
| `turpin withdraw VERSION REASON` | controller | owner | records a release that is to be replaced or abandoned as [withdrawn](#valid-releases); refuses a version with no tag and an empty reason; safe to rerun | controller: the owner's git login (push the tag) |
| `turpin status ENV`, `list [ENV]` | controller | owner | digests ENV runs (`RepoDigests`; for a `jobs` workload, the digests of `current`'s images that are on the host), their record, each deploy's [source](#a-builds-source), the `workload`, deploy state, the run folder's `state`, whether it lags and whether a request is running or died part-way, host files against the payload's (a check); `list` gives each released version one line however many tags carry it, its record read from the release prefix's tag, else each history prefix's in turn; `list ENV`: the records beside what ENV runs; `list` with no ENV: every released version with the environments that run it, each environment's host read once, then, by name, a line for each environment that runs no listed release (with its commit and [source](#a-builds-source)), has nothing deployed or has a host that cannot be read; `list ENV` ends with the same line for ENV where ENV runs a build that is no listed release; an unread host is an error (exit 3), and the others are still listed; `--resync` re-syncs ENV's run folder ([The run folder](#the-run-folder)) | controller: its `skopeo` login (read), the owner's `ssh` key; for `list` with no ENV, the owner's `ssh` key to each environment's host |
| `turpin prune [--dry-run]` | controller; `turpin remove` on the builder | owner | the controller picks the unneeded candidates, reading every environment's state and the registry with its own login, and sends the list to the builder (`[turpin.build].on`), with the digests releases holds as its keep list; the builder's removal credential removes them; never releases. `--dry-run` lists and sends nothing. A candidate the builder fails to remove is an error, and the rest are removed, exit 3 ([the pivot](#errors-results-and-the-pivot)) | controller: its `skopeo` login (read), `ssh` to every host and the builder. Builder: its `skopeo` login (read candidates) and its [removal credential](#logins) (remove candidates, through the Artifacts API) |
| `turpin login COMPONENT` | controller; on the component's machine, `turpin login` (builder, copier) or `turpin-host login` (an environment) | owner | the owner's one `docker-config` login for `controller`, `builder`, `copier` or an environment (its deployer): asks for the registry user, reads the token at a hidden prompt, and sends both on standard input to the component's machine ([§3](#3-oci-registry-integration) says which login each makes). Prints nothing of the token | the owner's `ssh` key to the component's machine; writes only that component's login |
| `turpin env create\|destroy NAME`, `env list` | deployer, on the environment's host; `env list` the controller | owner, on the environment's host; `env list`: the owner, on the controller | `env list`: the profile's environments, each with its name, role, host and its URL where it has one, from the profile alone, with no host read. `create`: an ephemeral environment from the profile template: user, state folder, run folder (`destroy` removes it), `.env` (secrets at a hidden prompt), Compose project (a `service` workload's); the `env-*` hooks | deployer: the deploy user and *root-ops*; none for `env list` |
| `turpin host-install ENV` | controller | owner | installs or updates `turpin-host` and libraries on ENV's host; installs `jq` if missing; refuses if `flock` or the tools its credential kind needs (`oci`) are absent. For an environment it also makes the state folder, its `.env` and the run folders of APP's environments on the host ([§11](#the-run-folder)). Refuses environments that would remove each other's host files ([§9](#9-gates-and-checks)); writes the allowlist's lines for each `{env}` destination ([*Host files per environment*](#host-files-per-environment)) | the owner's `ssh` key, as a user with `sudo` on the target machine, to install into `/usr/local` |
| `turpin-host deploy APP ENV < request` | deployer | `turpin deploy` | [§11](#11-on-the-host)'s steps. The request: `request_id`, `repeat`, `app`, `env`, `role`, `sha`, `version`, `images` by digest, `repo`, `login`, `login_component`, `payload_image`, `pull_timeout`, `lock`, `project`, `url`, `wait`, `lock_wait`, `check`, `local`, `record`, `set_aside`, `host_files`, `env_join`, `source` ([A build's source](#a-builds-source)) | the machine user's `docker` login (pull); the deploy user and *root-ops* |
| `turpin-host rollback APP ENV < request` | deployer | `turpin rollback` | [§11](#11-on-the-host)'s rollback. The request: `request_id`, `repeat`, `app`, `env`, `role`, `login`, `repo`, `lock`, `project`, `pull_timeout`, `wait`, `lock_wait`, `fallback` | as for `deploy` |
| `turpin-host compose APP ENV ARGS...` | deployer | the owner or an application's script, on the host | Compose against `current`'s folder, with the deploy's own project name, `--project-directory`, env files and compose files ([§11](#11-on-the-host)), holding the environment's lock while it runs; refuses where there is no `current`, where the lock is held, or for a `jobs` workload, which has nothing for Compose to run | the deploy user (Docker); no `sudo` and no `root-ops` |
| `turpin-host status APP ENV --json` | deployer | `status`, `list`, `prune`, release, the rehearsal-level gate, production's version read | what runs (a `jobs` workload's `current` images that are on the host), the `workload`, its record, state, the run folder's `state`, whether it lags, whether a request is live ([§11](#11-on-the-host), *The last request*) and whether `last_request` is `running`, as a [result object](#errors-results-and-the-pivot); with `--resync`, it takes the lock and re-syncs the run folder | the deploy user (reads its state) |
| `turpin promote APP < request` | release copier | `turpin release` and `turpin deploy --unrecorded`, on `[turpin.release].copy_on` with `copy_login` | image set to releases by digest, then the record; the controller only reads. The request, in the registry port's terms: `login`, `candidates`, `releases`, `commit`, `images` (name to digest), `version` and `record` (the release record), the last two null for `--unrecorded`. It prints `copied TAG` or `kept TAG` for each tag | its `skopeo` login (read candidates, write releases) |
| `turpin remove APP < request` | builder | `turpin prune`, on `[turpin.build].on` with the build login | remove each candidate the controller chose, through the Artifacts API ([the registry adapter](#the-registry-adapter)), only while the tag still has that digest, and never a digest in `keep`; an absent tag is done. The request: `login`, `candidates`, `removes` (`commit`, `image`, `digest`) and `keep` (the digests releases holds); the set of tags this prune removes is derived from `removes`. It prints `removed`, `tag-moved`, `already-gone` or `shared` and the tag for each | its `skopeo` login (read candidates) and its [removal credential](#logins) (remove candidates) |
| `turpin-host login APP deployer ENV` | deployer | `turpin login ENV`, on the environment's host | `docker login --password-stdin` for the machine user, user and token on standard input | writes only that deployer's login |
| `turpin-host run-folder APP ENV` | deployer | `host-install` | makes ENV's run folder where it lacks one and fills it from `state.json` and `current`'s `turpin.env` where they exist, else `state` `none` ([The run folder](#the-run-folder)); takes no lock and leaves an existing folder's files alone | the deploy user |
| `turpin-host allowlist APP < lines` | deployer | `host-install`, as root | the root-owned allowlist | root, through `host-install`'s `sudo` |
| `turpin-host env create\|destroy NAME` | deployer | `turpin env` | an ephemeral environment | the deploy user and *root-ops* |
| `turpin-host root-ops ...` | deployer | payload steps and `env`, by one `sudo` rule | the deploy user's root operations ([privileges](#privileges)) | root, by the one `sudo` rule |

A `turpin` another `turpin` calls (`build`, `promote`, `remove`, `login`) is given
`TURPIN_CALLED=1` on the `ssh` command line, since `ssh` carries no
environment, and writes its gates and result on standard error as the host
does: `@gate` lines ([§6](#6-commands)) and a last `@result` line
([§11](#11-on-the-host)). A build passed to the builder carries
`TURPIN_ON_BUILD_HOST=1` and is not retried; `promote`, `remove` and `login`
are safe to repeat and are. A `--local` image is tagged
`turpin-local/APP-IMAGE:SHA`, a name the build hook is given in
`TURPIN_BUILD_TAG_IMAGE`. A build's failed store query stops it, exit 75 for a
blip and 2 for a fundamental error; a `login` for an unknown component, or for
an environment that shares the builder's login ([Logins](#logins)), is refused,
exit 1, before anything is asked.

`prune` removes a candidate only if built before the newest release was made,
not released, and not run by any current or previous deploy. "Built" is the
image's `org.opencontainers.image.created` label, the time the build started
(skopeo gives no push time); a build begun before a release and pushed after
costs a rebuild.

### Examples

What the owner types at each step is
in [docs/1.2 *Making a release, then deploying it*](../../../../docs/1.2-change-lifecycle.md#making-a-release-then-deploying-it).

Sent by one script to another, as the scripts run them. Each `ssh` is one
non-interactive call: the command runs, its exit status and error output come
back, and the connection closes. Its standard input carries its data, or its
request or an empty line held open, as [interruption](#interruption) says. On
the same machine the call is the same without `ssh`. The aliases are the
profile's, defined in `~/.ssh/config`. To be easy to read, the examples differ
from the real calls:

- each request is a here-string, which closes the input;
- the empty line is left out;
- the deploy request's JSON is spread over several lines.

**Before the first run**, since no `ssh` has a terminal, the operator:

- loads the `ssh` key into an agent;
- adds each host to `known_hosts`;
- gives the host user that `host-install` connects as `sudo` without a
  password; on the controller's own machine, which has the operator's terminal,
  `host-install` may prompt for the `sudo` password instead.

```sh
# turpin deploy, to the environment's host: the request on standard input
ssh tle-rehearsal "turpin-host deploy tile-lite-elite rehearsal" <<< "$request"

# turpin status, list, prune and the gates, reading an environment's state
ssh tle-production "turpin-host status tile-lite-elite production --json"

# turpin release, to the copier's host: the image set and record to releases
ssh "$copy_on" "turpin promote tile-lite-elite" <<< "$request"

# turpin prune, to the builder's host: the candidates to remove
ssh "$build_on" "turpin remove tile-lite-elite" <<< "$request"

# turpin build, typed on the controller's host, passing itself to the builder's
ssh "$build_on" "TURPIN_ON_BUILD_HOST=1 turpin build 3f2a9c1"

# a payload step on the host, reaching root through the one sudo rule
sudo -n turpin-host root-ops ...
```

A request is one JSON object, with the fields the table lists for its command.
For a deploy, in part:

```json
{"app": "tile-lite-elite", "env": "rehearsal", "role": "rehearsal",
 "sha": "3f2a9c1…", "version": "0.10.2",
 "images": {"server": "sha256:…", "web": "sha256:…"}, "...": "…"}
```

Started by a timer on Dark Portal's builder host:

```sh
TURPIN_ON_BUILD_HOST=1 turpin build
```

### Which checkout

A run acts on one checkout of one application, chosen by how it was started
(#117's G11, #336 *Turpin acts on the wrong application*; G14, #338
*Turpin profile override at a shell*):

| Run | Checkout | Outside a checkout | `TURPIN_REPO` | `TURPIN_PROFILE` |
| --- | --- | --- | --- | --- |
| typed at a shell | the working tree of the current folder | refuses, exit 2, advising to run from the application's checkout | ignored; where it names another checkout, a note says so | ignored; where it names a file other than the checkout's own profile, a note says so |
| passed on by another `turpin` (`TURPIN_CALLED=1`), or a build a timer starts on the builder (`TURPIN_ON_BUILD_HOST=1`) | `TURPIN_REPO`, else the current folder's working tree | refuses, exit 2, advising to set `TURPIN_REPO` | read | ignored, with no note |

A run typed at a shell ignores `TURPIN_REPO` because one left set in a shell
start-up file (`~/.profile`, `~/.bashrc`) would otherwise send a run in one
application's folder to another's checkout. A run passed on or timed reads it,
since an `ssh` session and a timer start in the home folder.

No `turpin` run takes its profile from `TURPIN_PROFILE`: the profile always
follows the checkout. Only `turpin-host env`, which has no checkout, needs it
named, and it reads it. `turpin env create|destroy`:

- sets `TURPIN_PROFILE` for `turpin-host env`, to the profile of the current
  folder's checkout and in that call's environment alone;
- refuses a checkout with no profile, exit 2, before calling `turpin-host`.

**Every command that reads the profile names the application and checkout on
standard error, once, when it has read it:**

- it is before the command changes anything;
- a run another `turpin` called writes none, since its standard error is that
  caller's protocol (`@gate`, [§6](#6-commands), and `@result`,
  [§11](#11-on-the-host));
- the run log's `checkout` event records the application, the path and the
  way chosen.

The lines a shell run or a timed run can write:

```text
turpin: dark-portal at /home/steve/dark-portal (the current folder)
turpin: dark-portal at /home/steve/dark-portal (TURPIN_REPO, passed on or timed)
turpin: dark-portal at /home/steve/dark-portal (the current folder, passed on or timed)
turpin: TURPIN_REPO is ignored outside a passed-on or timed run: acting on the current folder's checkout; unset it in the shell's start-up file to silence this
turpin: TURPIN_PROFILE is ignored: reading the checkout's profile; unset it in the shell's start-up file to silence this
turpin: /home/steve is not in a git repository: run from the application's checkout
turpin: /home/dark-portal is not in a git repository: set TURPIN_REPO to the application's checkout
```

Standard output carries none of these lines.

### Privileges

Each component holds least access, apart from the deployer's root (the *Root*
point), and the *Privileges* column of
[the commands](#the-commands) says which credential each
command uses. An `ssh` key is used only where the component is on another
machine; on the same one `turpin` runs `turpin-host` directly. The registry's
side of each login is [§3](#3-oci-registry-integration)'s policy, GitHub's is
[§4](#4-github-integration)'s. The split of access:

- GitHub: the controller holds the API credential, the owner's `gh` login used
  by the board model, and is the one component that pushes to git; the builder
  only fetches, and the copier and deployer have no GitHub credential
  ([§4](#4-github-integration)).
- `ssh`: the controller is the one component that calls out by it.
- Registry: the controller only reads; the builder writes and removes
  candidates and reads nothing of releases; the copier writes releases; each
  deployer pulls what its role reads. Tile Lite Elite's preview deployer uses
  the builder's login, which can also write candidates.
- Root: the payload's steps reach root through *root-ops*, the `sudo` rule
  `host-install` writes ([§11](#11-on-the-host) lists what it may do). By
  default the deploy user is the user who ran `host-install`, which has full
  `sudo`, so *root-ops* only routes the steps; a dedicated deploy user, with
  the rule changed by hand, reaches root only through it. Either way the deploy
  user is root-equivalent through Docker, so *root-ops* guards against
  mistakes; the deploy user is trusted as root.

### Flags that set a gate aside

Each takes a reason, kept in the record if there
is one and always in the run log:

| Flag | Sets aside |
| --- | --- |
| `--emergency REASON` (release) | the commit being on `main`, and its containing every valid release |
| `--skip-rehearsal REASON` (release) | rehearsal having passed this commit; raises the retrospective issue ([§10](#10-the-release-and-its-record)) |
| `--unrecorded REASON` (production deploy) | the need for a record: REF is a full SHA, copied to releases by the release copier as `SHA-IMAGE` (no-op where the same digests are present; another digest refuses); no version spent, nothing to settle |
| `--downgrade REASON` (production deploy) | the release containing what production runs, and so its being [valid](#valid-releases); a withdrawn release that contains it is refused all the same |
| `--off-level REASON` (rehearsal deploy) | a cycle starting from production's level |
| `--set-aside GATE REASON` | a gate in `[release].overridable`: a hook's name, or `milestone` |
| `--confirm N=REASON` (release; repeatable) | not a gate set aside: says why, for package N, a difference [the milestone gate](#the-milestone-gate) finds may stand; the record keeps N and the reason |

`--check` runs every gate and stops before anything changes (Tile Lite Elite's
`verify.sh` uses it). `deploy --wait[=MIN]` waits for the lock and for a hook
answering *not yet*, checking each minute, 60 minutes by default (Dark Portal's
longest wait outside its window is 50); at the limit it stops as a blip,
exit 75, naming what it waited for, with nothing changed.

### A build's source

Every deploy records where its build came from: the branches and the work
packages it delivers (#117's G15). It matters most for a build that is not a
release, which `list` otherwise names only by its commit. `turpin deploy` works
the source out once, after the controller's gates and before it first calls
the host, since the branch may later be deleted, rebased or moved on, and sends
it in the request as `source`. The host keeps it in the deploy's `meta.json`
([§11](#11-on-the-host)), and `status` and `list` read it from the host alone,
so it follows a deploy through a rollback.

- **Branches**: after a `git fetch origin` (a failure is logged, and a stale
  view is all it costs), the branches of `origin` and of the checkout (for a
  commit not yet pushed) whose tip is the commit, named without `origin/`, each
  once, in name order. Where none has it as its tip, the branches that hold it;
  where `main` is among those, `main` alone, since every branch made from
  `main` after the commit holds it too.
- **Work packages**: the issues named on the lines that begin `Refs #N` or
  `Delivers #N` (`Refs` alone may take a colon, `Refs: #N`) in the messages of the commits in `origin/main..COMMIT`, oldest
  first, each once, as written (`#N` or `OWNER/REPO#N`), since a commit on a
  project's branch names the work package it delivers
  ([docs/1.2](../../../../docs/1.2-change-lifecycle.md) §2.5). None for a
  commit on `main`. Turpin reads the lines from the whole message: git's
  trailer parser needs a colon, which `Refs #N` lacks, and an attribution
  paragraph follows the line.

`source` is `{"branches": [...], "work_packages": [...]}`. Either list is empty
where:

- nothing was found;
- a git failure stopped Turpin working it out, which is logged and never stops
  the deploy.

A deploy whose payload predates G15 writes no `source` key, and its lines name
only the commit. `status` and `list` read a missing or `null` `source`, or a
missing or `null` list in it, as naming nothing; any other `source` that is not
an object of lists of names makes the host's status unreadable.

`list` and `status` give the source as `branch B` (`branches B1, B2`) and
`work package #N` (`work packages #N1, #N2`), each list where it is not empty:

```text
rehearsal: runs no listed release (commit eb25bd9dd749, branch claude/x, work package #684)
current: deploy 7 commit eb25bd9dd749c3f0e1a2b4c5d6e7f8091a2b3c4d version 0.11.1 smoke passed 2026-12-13T21:02:11Z (branch claude/x, work package #684)
```

## 7. Deployment model

The programs are designed to run distributed, so each component is placed
wherever suits it, on one machine or several, and differently for each
application:

- The controller, builder and release copier each run in a *tool environment*;
  the controller's is the one a run is started from.
- Each deployer runs beside the application environment it changes, one
  running copy of the application ([roles](#application-environments)), as
  that environment's *deploy user* ([§11](#11-on-the-host)).
- A *host* is a machine running one or more environments.
- The application's profile (`app-profile.toml`, [§8](#8-profile-and-hooks))
  names the host for each component, and a program is installed on every host
  where one of its components runs.
- Every component has a registry login of its own, so components sharing a
  host keep separate logins ([§3](#3-oci-registry-integration)).
- `turpin build`, typed on the controller's host, is passed by `ssh` to the
  builder's (`[turpin.build].on`), where the same command runs as the builder.
  A command started on the builder's own host, such as a timer's, sets
  `TURPIN_ON_BUILD_HOST=1`, so it builds there rather than passing itself on.
- `turpin promote` and `turpin remove` are passed the same way, by `turpin
  release` to the copier's host (`[turpin.release].copy_on`) and by `prune` to
  the builder's; `turpin login` passes itself to the builder's or copier's.

The scripts live in the programme repository ([Layout](#layout)) and run from
three places:

| Scripts | Run from |
| --- | --- |
| `turpin` | the application's checkout, as `programme/scripts/deliver/turpin`, from the `programme/` submodule at the commit the application pins; on a builder or copier on another machine, and on an environment's host for `turpin env`, that machine's own checkout |
| `turpin-host` and `lib/` | on each environment's host, `/usr/local/bin/turpin-host` and `/usr/local/lib/turpin/`, copied there by `turpin host-install` |
| `payload/` and the hooks | the deploy's folder under the environment's [state folder](#11-on-the-host), taken out of the payload image |

Tile Lite Elite runs all four components on the owner's laptop, with a deployer
on each VM as well. Dark Portal runs its controller on the owner's machine and
its builder, release copier and test deployers on the non-production VM. The
[deployment views](#deployment-views) show each placement. Dark Portal's
workload is `jobs`, so its deployers run no Compose, and on its non-production
VM E3 to E6 share the host, each with its own state folder and deploy lock.
Its adoption, delphside/dark-portal#15
*#11 WP B Del 2 of 3: Build, release and deploy tooling*, gives each
environment host files named for it and scripts that read the image to run
from the environment's `current.env` ([§8](#8-profile-and-hooks),
[the run folder](#the-run-folder)).

### Deployment views

The deployment views show each host's environments, the technology inside
each component, and on each arrow what it carries, `[protocol]` and the
credential used. Every registry arrow, `[registry v2]`, is OCIR's
[protocol](#the-protocol), and a `turpin-host` arrow sends its request as JSON
on standard input ([§6](#6-commands)).

#### Tile Lite Elite

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart TB
  GH["<i>GitHub</i><br>[Software System]<br>delphside/tile-lite-elite: repository,<br>issues, Releases; the board"]
  subgraph LAPTOP["Owner's laptop: WSL"]
    subgraph TOOLS["tool environments"]
      CTL["<i>controller</i><br>[Component: Python, skopeo,<br>git, ssh]<br>skopeo auth file controller.json"]
      BM["<i>board model</i><br>[Container: Python]<br>GitHub adapter, reused"]
      BLD["<i>builder</i><br>[Component: Python, git, docker buildx,<br>skopeo, oci CLI]<br>skopeo auth file builder.json, docker login,<br>tle-builder API key"]
      COPY["<i>release copier</i><br>[Component: Python, skopeo]<br>skopeo auth file copier.json"]
    end
    subgraph PREV["preview"]
      DEPP["<i>deployer</i><br>[Component: docker compose,<br>flock]<br>the builder's docker login"]
    end
  end
  subgraph OCIR["OCI Registry"]
    CAND[("<i>tile-lite-elite/candidates</i><br>[Container: OCI repository]")]
    REL[("<i>tile-lite-elite/releases</i><br>[Container: OCI repository]")]
  end
  subgraph REHVM["Oracle VM: rehearsal"]
    DEPR["<i>deployer</i><br>[Component: docker compose, flock,<br>sudo, systemd, oci CLI]<br>instance principal (dynamic group tle-nonprod)"]
  end
  subgraph PRODVM["Oracle VM: production"]
    DEPX["<i>deployer</i><br>[Component: docker compose, flock,<br>sudo, systemd, oci CLI]<br>instance principal (dynamic group tle-prod)"]
  end
  GH -->|"fetch the commit<br>[git]<br>the machine's git login"| BLD
  CTL -->|"gate, checks, name, settle, publish<br>[Python call, in-process]"| BM
  BM -->|"checks, milestones, Release, settle<br>[GraphQL or REST, HTTPS]<br>owner's gh token"| GH
  CTL -->|"tag, bump main<br>[git]<br>owner's git login, admin bypass"| GH
  BLD -->|"push SHA-IMAGE<br>[registry v2]<br>tle-builder token"| CAND
  BLD -->|"remove pruned<br>[Artifacts API, HTTPS]<br>tle-builder API key"| CAND
  CAND -->|"digests, tags<br>[registry v2]<br>tle-controller token"| CTL
  REL -->|"digests, records<br>[registry v2]<br>tle-controller token"| CTL
  CTL -->|"turpin remove<br>[local process]"| BLD
  CTL -->|"turpin promote<br>[local process]"| COPY
  CAND -->|"read by digest<br>[registry v2]<br>tle-releaser token"| COPY
  COPY -->|"copy, VERSION-record<br>[registry v2]<br>tle-releaser token"| REL
  CTL -->|"deploy request<br>[local process]"| DEPP
  CTL -->|"deploy request<br>[ssh]<br>owner's ssh key"| DEPR
  CTL -->|"deploy request<br>[ssh]<br>owner's ssh key"| DEPX
  CTL -.->|"/health, a host with no turpin state<br>[HTTPS]"| DEPX
  CAND -->|"pull by digest<br>[registry v2]<br>tle-builder token"| DEPP
  CAND -->|"pull by digest<br>[registry v2]<br>instance principal (dynamic group tle-nonprod)"| DEPR
  REL -->|"pull by digest<br>[registry v2]<br>instance principal (dynamic group tle-prod)"| DEPX
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class CTL,BLD,COPY,DEPP,DEPR,DEPX,CAND,REL new
  class BM changed
  class GH unchanged
```

#### Dark Portal

```mermaid
%%{init: {"themeVariables": {"clusterBkg": "#ffffff", "clusterBorder": "#8c959f", "edgeLabelBackground": "#ffffff"}}}%%
flowchart TB
  GH["<i>GitHub</i><br>[Software System]<br>delphside/dark-portal: repository,<br>issues, Releases; the board"]
  subgraph OWNER["Owner's machine"]
    CTL["<i>controller</i><br>[Component: Python, skopeo,<br>git, ssh]<br>skopeo auth file controller.json"]
    BM["<i>board model</i><br>[Container: Python]<br>GitHub adapter, reused"]
  end
  subgraph OCIR["OCI Registry"]
    CAND[("<i>dark-portal/candidates</i><br>[Container: OCI repository]")]
    REL[("<i>dark-portal/releases</i><br>[Container: OCI repository]")]
  end
  subgraph NONPROD["Oracle VM: non-production"]
    subgraph TOOLS["tool environments"]
      BLD["<i>builder</i><br>[Component: Python, git, docker buildx,<br>skopeo, oci CLI]<br>E2, on a timer; the VM's instance principal"]
      COPY["<i>release copier</i><br>[Component: Python, skopeo, oci CLI]<br>Linux user dp-release;<br>dp-releaser's API key"]
    end
    subgraph TEST["E3 to E5 (role test)"]
      DEPT["<i>deployer</i><br>[Component: docker, flock,<br>sudo, systemd, oci CLI]<br>the VM's instance principal"]
    end
    subgraph REH["E6 (role rehearsal)"]
      DEPR["<i>deployer</i><br>[Component: docker, flock,<br>sudo, systemd, oci CLI]<br>the VM's instance principal"]
    end
  end
  subgraph PRODVM["Oracle VM: production"]
    DEPX["<i>deployer</i><br>[Component: docker, flock,<br>sudo, systemd, oci CLI]<br>the VM's instance principal"]
  end
  GH -->|"fetch the commit<br>[git]<br>the machine's git login"| BLD
  CTL -->|"gate, checks, name, settle, publish<br>[Python call, in-process]"| BM
  BM -->|"checks, milestones, Release, settle<br>[GraphQL or REST, HTTPS]<br>owner's gh token"| GH
  CTL -->|"tag, bump main<br>[git]<br>owner's git login, admin bypass"| GH
  BLD -->|"push SHA-IMAGE<br>[registry v2]<br>the VM's instance principal"| CAND
  BLD -->|"remove pruned<br>[Artifacts API, HTTPS]<br>the VM's instance principal"| CAND
  CAND -->|"digests, tags<br>[registry v2]<br>dp-controller token"| CTL
  REL -->|"digests, records<br>[registry v2]<br>dp-controller token"| CTL
  CTL -->|"turpin remove<br>[ssh]<br>owner's ssh key"| BLD
  CTL -->|"turpin promote<br>[ssh]<br>owner's ssh key"| COPY
  CAND -->|"read by digest<br>[registry v2]<br>dp-releaser API key"| COPY
  COPY -->|"copy, VERSION-record<br>[registry v2]<br>dp-releaser API key"| REL
  CTL -->|"deploy request<br>[ssh]<br>owner's ssh key"| DEPT
  CTL -->|"deploy request<br>[ssh]<br>owner's ssh key"| DEPR
  CTL -->|"deploy request<br>[ssh]<br>owner's ssh key"| DEPX
  CAND -->|"pull by digest<br>[registry v2]<br>the VM's instance principal"| DEPT
  CAND -->|"pull by digest<br>[registry v2]<br>the VM's instance principal"| DEPR
  REL -->|"pull by digest<br>[registry v2]<br>the VM's instance principal"| DEPX
  classDef unchanged    fill:#f6f8fa,stroke:#8c959f,color:#1f2328
  classDef new          fill:#dafbe1,stroke:#1a7f37,color:#0a3622
  classDef changed      fill:#fff8c5,stroke:#9a6700,color:#4d2d00
  class CTL,BLD,COPY,DEPT,DEPR,DEPX new
  class BM changed
  class GH,CAND,REL unchanged
```

#### Credential labels

The credential on an arrow or in a box is one of these:

| Label | What it is |
| --- | --- |
| instance principal (dynamic group X) | the VM's own identity, which the policy grants by the named dynamic group; its token comes from the `oci` CLI on the host ([§3](#3-oci-registry-integration)) |
| the VM's instance principal | the same, with the group not shown |
| `NAME token` | the auth token of Oracle user NAME, typed once at `turpin login` ([§3](#3-oci-registry-integration)) |
| `NAME API key` | the API key of Oracle user NAME, whose private key never leaves its machine ([logins](#logins)) |
| skopeo auth file, docker login | the logins `turpin login` makes: a file per component, and the machine user's `docker` login ([§3](#3-oci-registry-integration)) |
| owner's gh token | the controller's `gh` login ([§4](#4-github-integration)) |
| owner's git login, admin bypass | the owner's git credential, which bypasses `main`'s ruleset for the bump, where `main` has one ([§4](#4-github-integration)) |
| owner's ssh key | the owner's key for `ssh` to a host |
| the machine's git login | the credential the machine's `git` uses to fetch `origin`: none, as both applications' repositories are public; a private one needs a read-only fetch credential |

On Tile Lite Elite's laptop the controller, builder and copier run as one Linux
user with four logins (three skopeo auth files and the `docker` login) and the
builder's API key, and the
payload's deploy steps run on each host as its deploy user, reaching root
through `root-ops` ([privileges](#privileges)).

## 8. Profile and hooks

**Profile.** The application's `app-profile.toml` keeps its sections and gains
keys in them, never the registry address ([§3](#3-oci-registry-integration)). A
generic example, for an application `acme`, with Dark Portal's values in
comments (`dp:`); Tile Lite Elite's own profile and hooks are in
[its design](https://github.com/delphside/programme/blob/main/applications/tile-lite-elite/3.1.7-changes/workstreams/delivery-tooling/545-build-once/design.md):

```toml
application = "acme"

[release]
tag_prefix = "v"
history_prefixes = ["prod-"]               # earlier tags: history, release notes, version order and the `prod-*` tag of what production runs
announcement = "Released in v"             # starts settle's comment (§12); matched also with each history prefix
required_checks = ["ci"]                   # job or status names, as GitHub shows them
required_hooks = ["pre-deploy", "save-state", "migrate", "smoke", "restore-state"]
overridable = ["milestone"]

[release.verdict]                          # where the CI verdict comes from (`ci-passed`)
source = "actions"                         # or "status": commit statuses the application's own runner posts
event = "push"                             # actions only: the run's event, never a pull request's
branches = ["main", "release/*"]           # actions only: fnmatch patterns, matched against tag names too; at least one, none empty or matching every name (`*`)
# poster = "ci-runner"                     # status only: whose statuses count

[turpin]
candidates = "acme/candidates"             # dp: "dark-portal/candidates"
releases   = "acme/releases"               # dp: "dark-portal/releases"
images     = ["server", "web"]             # dp: ["dp"]; tag is SHA-IMAGE
payload_image = "server"
workload = "service"                       # dp: "jobs"; the default is "service"
join = ["docker-compose.yml"]              # dp: none; a jobs application needs no compose file

login = "docker-config"                    # the controller's own login: reads candidates and releases

[turpin.build]
on    = "controller"                       # dp: ssh alias of the non-production VM; builds and removes candidates
login = "docker-config"                    # dp: "oci-instance-principal"
args  = { ACME_BUILD_ID = "SHORT_SHA" }    # build arguments, each taken from a TURPIN_* value of the build

[turpin.release]
copy_on    = "controller"                  # dp: the non-production VM, user dp-release
copy_login = "docker-config"               # dp: "oci-api-key"

[[turpin.host_files]]
src  = "ops/backup.sh"
dest = "/opt/acme/backup.sh"
mode = "0755"
# a systemd unit adds: enable = true
# a dest may contain {env}, the environment's name (§11); dp: /etc/systemd/system/dp-hourly@{env}.service

[environments.preview]
role  = "preview"
host  = "controller"
login = "docker-config"
join  = ["docker-compose.preview.yml"]

[environments.rehearsal]
role  = "rehearsal"
ssh   = "acme-rehearsal"
login = "oci-instance-principal"
url   = "https://rehearsal.acme.example"

[environments.production]
role  = "production"
login = "oci-instance-principal"
host_files = true                          # default: true for roles rehearsal and production
# lock = "/var/lib/turpin/acme/host.lock"  # one deploy lock for a host's environments; not the jobs' own lock (dp: not set)
pull_timeout = 300

[hosts.production]                         # the ssh alias has one home where board-hosts.py reads it
ssh = "acme-production"
```

Also:

- a `login` is one of the [§3](#3-oci-registry-integration) credential kinds;
  where a component has none it is `docker-config`;
- `[turpin].fallback`, the sentence a failed first deploy prints;
- `[turpin.ephemeral]` (`user_prefix`, `home`, `secrets`), `turpin env`'s
  template;
- `[turpin].workload`, `"service"` or `"jobs"`
  ([a jobs application](#a-jobs-application));
- per environment `project` (Compose project, unused by a `jobs` workload) and
  `url`, which a hook is given as `TURPIN_URL` and which is also where
  `/health` is read;
- per environment the `ssh` alias, which where the environment names none is
  `[hosts.ENV].ssh`, the table `board-hosts.py` reads, so the alias has one home;
- `[turpin.build].args`, a table of build arguments, each named for one of the
  build's `TURPIN_*` values, without the prefix: `SHA`, `SHORT_SHA` (its first
  seven characters), `VERSION` or `CREATED`; the default `build` hook passes
  each to every image as `--set IMAGE.args.NAME=VALUE`. Read from the commit's
  profile, like `images`;
- `[versions].deployed` (`path`, `field`), where `/health` reports production's
  version ([§9](#9-gates-and-checks));
- `on` (builder), `copy_on` and `host` take `"controller"` (`"control-node"` still works);
  `on` and `copy_on` also take an `ssh` alias.

A setting missing or malformed is found where it is read, before it is used: in
a profile, in the reading machine's `~/.config/turpin/APP.env` or in a host's
`.env`. Whichever of `turpin` or `turpin-host` reads it raises a fundamental
technical error, exit 2, naming the key, or the line where the file does not
parse, since it is the operator's to fix.

Each key is read from one of two profiles:

- the commit's: `required_checks`, `required_hooks`, `overridable`, `images`,
  `payload_image` and `[turpin.build].args`, read by the gates and the build, and
  the keys a host reads, carried in the payload with the hooks: `required_hooks`,
  `overridable`, `[turpin].fallback`, `[turpin].workload`, `join`,
  `[[turpin.host_files]]`, `[turpin.ephemeral]` and `application`. The
  payload's `profile.json` is the commit's profile cut to those keys, named
  once in the board's `shipping.py` as `HOST_READS`, so a change to any other
  key (a board key, say) changes nothing the image carries;
- the controller's working tree: every other key, including each
  environment's host, role, `login`, `host_files`, `pull_timeout` and `lock`.

**Hooks** are executables in the application's `turpin/hooks/`, carried in the
payload. A `required_hooks` hook missing or not executable refuses; any other
missing hook is a no-op. Only `build` has a default.

| Exit | Meaning |
| --- | --- |
| 0 | passed |
| 75 | not yet: `pre-deploy` retries each minute under `--wait`, to its limit, and otherwise stops, either way as a blip, exit 75; `release-check` stops the release as a blip, exit 75; a check is a warning; any other hook, `smoke` and the step hooks included, is as `other` |
| other | refused (a gate hook), or the step failed (a step hook): a business error naming the hook, exit 1; except exit 1 from a rollback's `restore-state`, which is a refusal (the paragraph in this section that begins *In a rollback, `restore-state` exits 1 only where*) |
| killed by a signal | an unexpected error naming the hook and the signal, exit 70 ([docs/1.10](../../../../docs/1.10-development-standards.md#what-a-scripts-exit-status-means)) |

**The `build` hook writes OCI image layouts.** It builds each image of the set
and writes it as an OCI image layout, a directory holding that one image,
naming on standard output one line per image: its name and its layout's
directory. Buildx writes one with `--output type=oci,dest=DIR,tar=false`,
every platform in one index; both applications' hooks use it, passing
`--builder turpin` to `docker buildx bake`, the Buildx builder
[the builder's dependencies](#the-components) name. The builder pushes each
layout ([the registry adapter](#the-registry-adapter)), so the hook needs no
registry login. With `TURPIN_LOCAL` set, the hook loads the images into local
Docker instead and prints their names only.

**The hook sets the labels**: `org.opencontainers.image.revision`, `.version`
and `.created`, from `TURPIN_SHA`, `TURPIN_VERSION` and `TURPIN_CREATED`, the
time `build` started in RFC 3339 form, UTC, which it sets once per build. A
label cannot be added after the push without changing the digest, so `build`
reads them, before any push, from the configuration of each platform image in
each layout, passing over attestation manifests, which carry none, and refuses
an image whose labels differ, exit 1, pushing nothing.

**The default hook** bakes one target per name in the profile's `images`, the
target named as the image. It writes each to a directory it creates in the
worktree, `.turpin/oci/IMAGE`, and prints the lines; each directory is then
the `DIR` the builder pushes with
`skopeo copy --all --preserve-digests oci:DIR`. With `TURPIN_LOCAL` set, it
runs `docker buildx bake --builder turpin --load` instead.

```sh
docker buildx bake --builder turpin \
  --set "IMAGE.labels.org.opencontainers.image.revision=$TURPIN_SHA" \
  --set "IMAGE.labels.org.opencontainers.image.version=$TURPIN_VERSION" \
  --set "IMAGE.labels.org.opencontainers.image.created=$TURPIN_CREATED" \
  --set "IMAGE.output=type=oci,dest=.turpin/oci/IMAGE,tar=false" IMAGE
```

The `--load` form sets the same labels.

Each hook gets `TURPIN_APP`, `TURPIN_ENV`, `TURPIN_ROLE` (`controller` for
the release step, `ephemeral` for create and destroy), `TURPIN_SHA`,
`TURPIN_VERSION`, `TURPIN_STATE` (state folder), `TURPIN_URL` (the
environment's `url`, empty where it has none), `TURPIN_IMAGE_<NAME>`
(each image by digest), for `build` `TURPIN_CREATED`, `TURPIN_SHORT_SHA` and,
under `--local` only, `TURPIN_LOCAL=1`, and for `release-check` `TURPIN_PLAN`:
the planned release, whose milestone does not have the version's name until
[§10](#10-the-release-and-its-record) step 7, empty where there is none. A hook that cannot judge answers refused.

**A deploy's hooks on the host** (`save-state`, `migrate`, `smoke` and
`restore-state`) are also told their deploy ([§11](#11-on-the-host)), so a hook
need not work it out or copy what the deploy runs:

- `TURPIN_DEPLOY`, the deploy's number: for `save-state`, `migrate` and `smoke`
  `pending`'s; for `restore-state` the number of the deploy being undone, below;
- `TURPIN_DEPLOY_DIR`, that deploy's folder;
- `TURPIN_COMPOSE`, a command line that runs Compose exactly as the deploy does:
  `docker compose -p PROJECT --project-directory DIR --env-file .env
  --env-file DIR/turpin.env -f DIR/FILE...`, each word quoted for the shell, so
  `eval "$TURPIN_COMPOSE run --rm server --migrate-only"` runs a one-off container
  with the volumes and environment the compose file gives. It is the one
  function `turpin-host compose` and the deploy's own steps use
  ([§11](#11-on-the-host)). A `jobs` workload has no Compose, so its hooks are
  given no `TURPIN_COMPOSE` and run the images with `docker run`, from
  `TURPIN_IMAGE_<NAME>`;

`pre-deploy` runs before the deploy has a number or a folder, and is given none of these, nor `post-deploy`, which
runs on the controller. `save-state` and `restore-state` also get deploy numbers, so neither
needs to know how far a deploy got:

- `save-state` gets `TURPIN_DEPLOY`, `pending`'s number, and `TURPIN_CURRENT`,
  `current`'s, absent where there is no `current`. It:
  1. removes any snapshot under `TURPIN_DEPLOY`;
  2. takes the snapshot keyed to `TURPIN_DEPLOY`;
  3. marks it complete;
  4. removes every snapshot but `TURPIN_DEPLOY`'s and `TURPIN_CURRENT`'s,
     since a rollback needs only `current`'s and a restore only `pending`'s.
- `restore-state` gets `TURPIN_DEPLOY`, the number of the deploy being undone:
  `pending`'s for a restore and `current`'s for a rollback. It restores that
  deploy's snapshot, and does nothing where it has no complete one, since then
  `save-state` never finished and nothing has changed the data.

**In a rollback, `restore-state` exits 1 only where nothing has changed since
the rollback began**, by this call or an earlier one:

- exit 1 is a refusal, and the host writes the state back
  ([§11](#11-on-the-host), *Rollback*);
- a hook killed part-way that finds its own partial restore on a rerun exits 2
  or more, as does any other failure.

In a restore after a failed deploy, exit 1 is a failure like any other. Where
its application has jobs, `restore-state` takes the lock they take, so any check
it makes before it copies and the copy are atomic against jobs.

**What a hook may leave stopped.** `save-state` may stop the server to take a
consistent snapshot, and `restore-state` may stop it to replace the data; neither
need start it again. Where a deploy fails before `compose up` on a host's first
deploy, the restore starts again each container that was running when the deploy
began ([§11](#11-on-the-host), *A restore*), after `restore-state` has run, so the
data is restored before the server returns. On a host with a `current` the restore's
`compose up` starts everything. A `jobs` workload has no container to start
([§11](#11-on-the-host), *A restore*).

Tile Lite Elite's hooks, one by one, are in [its design](https://github.com/delphside/programme/blob/main/applications/tile-lite-elite/3.1.7-changes/workstreams/delivery-tooling/545-build-once/design.md). Dark Portal's, as an example of another application's:

| Hook | Kind | Component | Dark Portal |
| --- | --- | --- | --- |
| `build` | step | builder | `docker buildx bake --builder turpin`, arm64 and amd64, to OCI layouts |
| `release-check` | gate | controller | none |
| `pre-deploy` | gate | deployer | the deploy window, the VM-wide lock and the daily job (delphside/dark-portal's 5.3.7 *How building, releasing and deploying work*) |
| `save-state` | step | deployer | copy DuckLake catalog aside, keyed to `TURPIN_DEPLOY` |
| `migrate` | step | deployer | catalog migrations |
| `smoke` | gate | deployer | release's own checks, by `docker run` of the images in `TURPIN_IMAGE_DP` |
| `restore-state` | step | deployer | restore `TURPIN_DEPLOY`'s catalog copy, if complete; bronze untouched; in a rollback, refuses (1) where the undone deploy ran a migration and a job has committed since (delphside/dark-portal's 5.3.7 *How building, releasing and deploying work*) |
| `post-deploy` | check | controller | waits for the first hourly run after the deploy (delphside/dark-portal's 5.3.7) |
| `env-create`, `env-destroy` | step | deployer | user, `/srv/dp/NAME` |

In Dark Portal's adoption (delphside/dark-portal#15
*#11 WP B Del 2 of 3: Build, release and deploy tooling*) its `pre-deploy`
judges the VM's jobs, which share one lock of their own that the profile's
`lock` does not name; its scripts read `current.env` and `state` as
[a jobs application](#a-jobs-application) says.

The optional `bump` step runs in the worktree that
bumps `main`, with `TURPIN_VERSION`, for a lockfile refresh the version pattern
cannot do.

### A jobs application

An application whose `[turpin].workload` is `"jobs"` has no long-running
container: timers of its own start containers that run to completion. Each
environment still has its own deploy, state, restore and rollback, and differs
from a `service` workload as follows; [§9](#9-gates-and-checks) holds the gates
and [§11](#11-on-the-host) the mechanics.

| Aspect | `service` (the default) | `jobs` |
| --- | --- | --- |
| Compose | `join` names the compose file, which Compose runs | none run; `join` may name other files, which are copied; no `TURPIN_COMPOSE` |
| exact-bytes check | the project's running containers | the images on the host |
| `running` and `compose-up` in the deploy's folder | written | not written |
| `turpin status` | the digests of the running containers | the digests of `current`'s images on the host; a missing image is reported as a difference, as a host file's is |

**The application's scripts read the environment's image and state from its run
folder**, `current.env` and `state`, the one supported interface
([The run folder](#the-run-folder) says what it holds and when it is written).
An application that mounts it into a container mounts the folder, read-only, so
it sees each rename.

**A job never starts while the host is changing.** The application's timer
script or the job it starts makes the check, as any user, by reading the run
folder's `state` while it holds the jobs' own lock; a job that writes nothing a
deploy changes (Dark Portal's probe) may skip it. It starts no job,
or does no work, while `state` is:

- `changing`, at any step: a deploy or rollback is changing the host, and one
  killed part-way leaves it until `turpin rollback ENV` runs; the run folder
  can also lag `state.json` ([The run folder](#the-run-folder));
- `failed: the restore did not complete`, until `turpin rollback ENV` ends it;
- `none`; `failed, no previous deploy`; `preparing` where there is no
  `current.env`: no deploy has finished, so there is no image, and the script
  reports its own fundamental error.

The states `preparing`, `finished` and `restored` let it run, on the image
`current.env` names, where there is one: `preparing`, where a deploy waiting
under `--wait` stays, has changed nothing a job runs on. The check is made each
time the job takes the lock afresh: a job that retries releases the lock
between attempts, and checks again at the next. A job that waited or retried
also compares its own image with `current.env`'s when it takes the lock, and
stops where they differ, since it cannot switch image in place. Turpin retries
nothing: the application either waits for the state to clear, up to a bound of
its own, then runs on the image `current.env` names then, or exits 75 and the
run is skipped until the timer's next start. The application chooses, and under
systemd an exit of 75 leaves the unit failed unless the unit allows it. A job
that a hook runs (`smoke`, say), given `TURPIN_IMAGE_<NAME>`, makes no check,
since `save-state`, `migrate` and `smoke` run under `changing`.

`pre-deploy` tests the jobs' lock and answers 75 while a job runs. A hook that
copies or changes the application's state (`save-state`, `migrate`,
`restore-state`) takes the jobs' own lock for its work, or has the job it
starts take it, so a job begun under `preparing` finishes before step 7's hooks
touch the state, and a job that reads `changing` holds off; the lock-wait bound
is the application's. Where those hooks do not take the lock, jobs are
unguarded. Jobs of other environments on the host are unaffected.

**`lock` names a different file from the jobs' own lock, or none.** The
deploy's lock is per environment unless `lock` names a path, which the
environments of one host may share. A hook that starts a job, `migrate` for
one, would wait on the deploy's own lock if `lock` named the lock the jobs
take, and neither would finish. The application's `pre-deploy` hook judges
whether its jobs are clear.

**Everything here is opt-in by profile key.** A profile with no `workload`
deploys as a `service` workload, as Tile Lite Elite's does, and gains only:

- `current.env` and `state` in the run folder, which nothing of its own reads;
- `workload` in each deploy's `meta.json`;
- `workload` in `turpin status`.

Host files named for the environment are opt-in by `{env}` in a `dest`
([*Host files per environment*](#host-files-per-environment)).

**Before an environment's first `jobs` deploy after `service` ones, the owner
runs `turpin-host compose APP ENV down`**, since a deploy neither stops
containers a `service` deploy left nor starts any. Where that was forgotten,
`turpin-host compose` refuses the `jobs` workload with exit 1, and the owner
brings the containers down by hand as the deploy user, with:

```sh
docker compose -p PROJECT down
```

Moving from `jobs` to `service` needs nothing brought down: the first `service`
deploy's `compose up` starts the containers.

## 9. Gates and checks

A gate refuses and work stops; a check reports and a person decides. A check's
failure is a warning and leaves the exit status alone, except settle's after a
production deploy, an error after the deploy's
[pivot](#errors-results-and-the-pivot), exit 3 ([§12](#12-settling)).

| Where | For | Criterion | Kind | Set aside by |
| --- | --- | --- | --- | --- |
| build | nothing local | clean worktree of a remote commit | gate | `--local` (preview) |
| build | no overwrite | existing `SHA-IMAGE` not rebuilt; failed registry query stops the build, exit by type (75 or 2); releases tags never overwritten | gate | — |
| every deploy | exact bytes | pulled by digest; revision label is the SHA; then, at step 9, a `service` workload's running `RepoDigests` match, or a `jobs` workload's images are each on the host under their digest (`docker image inspect REF@DIGEST`); under `--local`, either workload's image id and label match | gate | — |
| every deploy | no overlap | lock free, held to the end | gate | nothing (`--wait` waits) |
| every deploy | *state gate* | the state admits a new deploy, by [§11](#11-on-the-host)'s state table: none, `preparing`, `finished`, `restored` or `failed, no previous deploy`; `changing` and a failed restore refuse, naming the step reached and `turpin rollback ENV` | gate | nothing: `turpin rollback` |
| deploy, release | application's hooks | every `required_hooks` hook present and executable; `pre-deploy` (deploy) and `release-check` (release) pass | gate | the two hooks by `--set-aside`, where overridable |
| every deploy | allowed host files | where `host_files` is true, a host file whose destination (with `{env}` expanded), source or mode is off the allowlist refuses ([§11](#11-on-the-host)) | gate | nothing: rerun `turpin host-install` |
| deploy, host-install | no mutual removal | two environments of one application on one host both installing host files refuse, unless every installed `dest` contains `{env}` ([*Host files per environment*](#host-files-per-environment)) | gate | nothing: `host_files = false` on all but one, or name each `dest` for its environment |
| every deploy | failure keeps previous | `migrate` fails, the step-9 image check fails or `smoke` refuses: restore ([§11](#11-on-the-host)) | gate | — |
| rollback that moves the host to `previous` | nothing to lose | the application's `restore-state` exits 1, where nothing has changed yet ([§8](#8-profile-and-hooks)); Dark Portal's does so once a job has committed since the undone deploy's migration. The rollback's outcome is `refused`, the state it found written back | gate | nothing: fix forward |
| rehearsal deploy | production's level | a [cycle](#stages)'s first deploy (first to a rehearsal-role environment since the last release was made: `deployed` in `current`'s or `previous`'s `meta.json` at or after, to the second, the newest release tag's creation date) is production's current record ([Which release production runs](#which-release-production-runs)), the same digests, pulled from candidates. Production running a build with no record refuses, as at the first cycle ([§14](#14-moving-tile-lite-elite-to-it)) | gate | `--off-level` |
| release | what rehearsal passed | rehearsal runs this commit's digests, last deploy finished, `smoke` passed, owner confirms the version | gate | `--skip-rehearsal` |
| release | ships `main` | commit on `origin/main` | gate | `--emergency` |
| release | emergency ships nothing unreleased | with `--emergency`, commit descends from the tag of the release production runs ([Which release production runs](#which-release-production-runs)), none of its later commits on `main` | gate | — |
| release | contains releases | commit contains every [valid release](#valid-releases) with a lower version, and the release production runs | gate | `--emergency`; `turpin withdraw` for a release to be replaced or abandoned, other than the one production runs |
| release | tests passed | every work package in the planned release has a *Functional user tests* or a *Technical tests* heading, and every box under the headings it has is ticked (`release.outstanding`); a package with neither heading refuses | gate; a check with `--emergency` | `--emergency` |
| release | CI passed | every `required_checks` check concludes `success` on the commit in the source `[release.verdict]` names (the `checks` row) | gate | — |
| release | version spent once | no tag for it; a `VERSION-record` in releases is reused if it has this commit and digests; above the newest release tag of any prefix | gate | — |
| release | the plan is what ships | the planned release, the `Delivers` lines and the files that ship agree, or each difference is confirmed with a reason ([The milestone gate](#the-milestone-gate)) | gate | `--set-aside milestone REASON` |
| release | no parent named for a delivery | a new commit that ships and names only a parent project is reported as a note ([The milestone gate](#the-milestone-gate)) | check | — |
| release | no silent drop | an item an earlier release in the range carried and this drops: `#N is in X but not carried by Y` ([§10](#10-the-release-and-its-record)) | check | — |
| production deploy | valid release | VERSION contains the commit production runs, and is not withdrawn ([Valid releases](#valid-releases)). Runs before `--unrecorded` copies anything | gate | `--downgrade`, to go back to a release that does not contain it, withdrawn or not |
| production deploy | made releases only | a record exists for VERSION; digests pulled from releases | gate | `--unrecorded` |
| after production deploy | board is current | `settle` ([§12](#12-settling)); failure reported, exit 3, deploy stands | check | — |
| after deploy | application's view | `post-deploy` hook, from the commit's hooks, run on the controller after a deploy finishes (on production, after settle), never under `--check` | check | — |
| after production deploy, after production rollback | the tag follows production | moved or left as [The production tag](#the-production-tag) says | check | — |
| after production deploy, after production rollback | withdrawn releases recorded | each release it took out of production is recorded, as [Valid releases](#valid-releases) says | check | — |
| any time | release's host files | `turpin status`: host files, `{env}` expanded, against the payload | check | — |

### The milestone gate

The rules are
[docs/1.2 *What a release contains*](../../../../docs/1.2-change-lifecycle.md#what-a-release-contains):
the plan says what should ship, the commits say what did, and the release is
made only where the two and the files that ship agree.

**The planned release.** It is an open milestone titled `plan-N`, and its open
issues are the plan.

- `N` is one more than the highest `plan-N` in any milestone's title or
  description, open or closed, so it is never reused. When the release is made,
  the milestone is renamed to the version and its description gains
  `Planned as plan-N` ([§10](#10-the-release-and-its-record) step 7).
- `board-release.py plan-new` opens the next one. An emergency has a planned
  release of its own, so it takes nothing from another plan and leaves nothing
  to move.
- `turpin release` makes the plan `--plan plan-N` names, or the only one open.
  Where several are open and none is named, or none is open, it refuses and
  lists those open.
- `board-release.py plans` is the pre-flight: for each open plan, each package,
  whether `main` delivers it, and each disagreement the gate would find at
  `main`'s tip. It leaves out a milestone that has the version's name already,
  because the version is known only to the gate, which `turpin release --check`
  runs. `board-check.py`'s milestone section prints the same. Neither
  reads a host, so for the range they take the `deployed/production` tag, or the
  newest release where there is none, and count as valid each release that
  contains that commit and is not withdrawn.

**What the commits say.** `refs.py` reads two trailers in a commit's message:

| Trailer | Meaning |
| --- | --- |
| `Delivers #N` | the commit lands finished work for package N |
| `Refs #N` | the commit is about N |

One commit can carry several of each, a line for each package. A merge commit's
trailers count as any other's. Everything that asks which issue a commit names
(the branch check, progress on the board) counts both. A commit that a later
commit in the range reverts, and that revert, say nothing. A line that is nearly
`Delivers #N`, because it says more (a title), has a colon, starts with a small
letter or is indented, delivers nothing. The gate and the pre-flights show it
and count it as naming its package. A revert may name several commits, and the
revert of a merge covers every commit the merge brought in.

**The sets the gate compares.** The *range* starts at the release production
runs ([§10](#10-the-release-and-its-record)). A *new* commit is one in the range
that no other valid release contains. What a commit ships is its difference from
its first parent, so a merge ships what it brings in. A merge that brings in
commits of production's release or another valid one, and no other commit that
ships, says nothing: an emergency's back into `main` is one. Neither does one
whose every commit has been reverted. A merge that takes `main` into a branch
ships `main`'s work, which is why docs/1.2 has it name no package. Only a work
package whose `Route` is Production Release counts; one of another route was
delivered by its own merge.

| Set | What is in it |
| --- | --- |
| planned | the open issues in the planned release. A closed one is ignored, unless a new commit delivers it: the gate then refuses, saying to reopen it |
| delivered | the packages that a new commit `Delivers` |
| shipped | the packages that a new commit names, by either trailer, where that commit changes a file that reaches the image (`shipping.py`, from the profile's `ships`; a version bump alone does not) |

| What the gate finds | Answer |
| --- | --- |
| planned, delivered and shipped | carried |
| planned, not delivered | refuses: move it to another plan; or confirm that this build delivers it |
| delivered, not planned | refuses: add it to this plan, or leave it out by a revert or an earlier commit. It cannot be confirmed, because the release contains it |
| planned, or delivered and shipped, with no `Route` | refuses: set its route |
| a milestone has the version's name already | refuses: move what is in it elsewhere and delete it. No reason is asked for the other findings |
| shipped, neither delivered nor planned | refuses: the release holds part of a package. Deliver it, or confirm that the part may ship |
| planned and delivered, not shipped | refuses: correct the trailer or the package's route, or confirm |
| planned, open and not a Production Release work package (a parent, a requirement, another route) | refuses: take it out of the plan |
| named only by `Refs`, in commits that ship nothing | nothing: the commits are its design or its documents |
| a new commit that ships and names no package | nothing: programme business as usual names its activity instead |

- The gate lists every finding at once, not the first only.
- **A confirmation has a reason.** `--confirm N=REASON`, repeatable, gives one
  without a terminal. Without `--expect`, `turpin release` asks for each finding
  that can be confirmed, and an empty reason leaves it unconfirmed. With
  `--expect` or `--check` nothing is asked. A confirmation that nothing needs is
  noted and changes nothing.
- **What is carried is the plan, exactly**: a confirmed package that is planned
  is carried and settled like any other. One that is not planned is recorded
  as a part that shipped, and is not settled.
- `--set-aside milestone REASON` stays: it carries the plan's work packages as
  they stand, with what the earlier releases in the range carried, and compares
  nothing. Where there is a plan to make the release from, a milestone
  that has the version's name still refuses. With no plan open it carries nothing of its own; with several open
  and none named it refuses, because it cannot tell which to carry.
- The *tests passed* gate reads the same planned release.

| Case | What happens |
| --- | --- |
| a package lands in several commits | the last says `Delivers`, the others `Refs`. A release cut between them refuses, because it holds part of the package |
| a release branch, or a fold, carries several packages | each package has its own `Delivers` line, in one commit or in several |
| a package lands before the plan that was to hold it | the next release from `main` contains it, so its gate refuses until the package is in that plan |
| the dependency update project | each update's commit says `Delivers`, because each is finished when it lands; the project is in the plan of the release the updates ride |
| a fix after the landing, before the release | says `Refs`: the package is delivered already |
| a fix in a later release, of a package reopened | says `Delivers` again, because the earlier delivery is in an earlier release |
| an emergency | its package is in its own plan. The commits after production's release are its own, so nothing on `main` is compared |
| a revert before the release | the package is planned and no longer delivered: move it. A revert of the revert delivers it again |
| a revert of a package that production runs | the revert is a change of its own, under its own package |
| a parent project | never planned. A commit that ships and names only a parent names no package, and is reported as a note |
| a release made and never deployed | its packages stay its own, and production's record lists them ([§10](#10-the-release-and-its-record)) |
| that release is overtaken by an emergency that stays live | it is not valid, so its commits are new again: its packages are delivered here and must be in this plan. The release manager moves them and closes its milestone |
| that release is then withdrawn | its commits are new again, so its packages are delivered here and must be in this plan; the finding names the withdrawn release whose milestone they are in |
| a commit from before `Delivers` existed | says `Refs` only, so its package is planned and not delivered: confirm it |
| a `Delivers` line was forgotten | the same. `main` is not rewritten |
| a `Delivers` line is wrong: too early, or another number | the commit is reverted and its change landed again with the right line. Neither the commit nor its revert says anything |
| one of a package's several deliveries is reverted | the others still deliver it, as with one update of a dependency update project |

**Before the landing.** `board-refs.py landing BASE HEAD` compares the same
sets for one branch, and reports a package that the branch's commits ship and
none delivers, and one delivered that ships nothing. It is a check, because a
package can land in parts. docs/1.2's fold runs it after the fold's commit.

**Moving an application to it.** The move is made between releases, with the
pin:

1. open a planned release for each release being planned, and move into it the
   open Production Release packages of the open semver milestone. Take anything
   else out of that milestone and delete it, because step 7 of
   [§10](#10-the-release-and-its-record) cannot give a plan a version whose name
   is taken;
2. change what the application has that reads a milestone by its version. Dark
   Portal has nothing that does. Tile Lite Elite has:
   - `check-release-version.sh`, run by its `release-check` hook, which is to read
     the milestone `TURPIN_PLAN` names;
   - the fallback `scripts/deliver/deploy.sh`, which reads, closes and opens
     milestones by version;
   - the documents that name a release's milestone by its version: 4.3.3 §1.2.4
     and §1.6, 4.3.6 §1 and §3 to §5, 4.3.7 §4.2, 4.3.12 §2, 4.3.13 §1.8, the
     diagrams `flavour-c-single-delivery-release.mmd` and
     `flavour-d-multi-delivery-release.mmd`, and its `CLAUDE.md`;
3. give each application's pull request template the `Delivers` line, which the
   post-merge hook reads to move the package on;
4. confirm, at the first release, each package that landed before the move.

The version is still set at the release build
([docs/1.2 *Scheduling a release*](../../../../docs/1.2-change-lifecycle.md#scheduling-a-release)).
delphside/tile-lite-elite#701 *App version set only at release* changes that
later, and allocates the version from the packages this gate carries.

### Which release production runs

For rehearsal's level, the release's carried range, its *contains releases* gate
and the emergency gate, it is the record in production's host state, read over
ssh, and the commit that record names. Where production's host has no `current`
at all (a production deployed before the tool), the rehearsal-level gate refuses
and needs `--off-level`, and does not read `/health`; the release reads it,
through `[versions].deployed` and the environment's `url`, for the other three,
and does not refuse: `/health` reports `VERSION+SHA`, the version and the commit
production runs. A `current` with no record (`--unrecorded`), or a `/health`
that cannot be read, makes the release refuse, and a `current` with no record
makes the rehearsal-level gate refuse.

The release's tag for that version is the one naming that commit, so where two
tags carry one version (Tile Lite Elite's `prod-0.10.1` names the commit
production runs and `v0.10.1` one that diverged from `main`) the range starts at
the right one. Where a commit is reported and no tag of its version names it,
the release refuses, naming each tag and its commit, even where the version has
only one tag. With no commit to go by, the first by prefix order is taken: the
release prefix, then each history prefix.

### The production tag

`deployed/production` is an annotated tag that names the commit of production's
last deploy or rollback that moved it. It is in the repository of every
application Turpin deploys to production, semver or not. Only an environment
whose role is production moves it, and the tag relies on an application having
one production environment, which nothing enforces. A run that cannot move it
warns ([when the tag stays](#when-the-tag-stays)).

- **`turpin deploy`** moves the tag to the deployed commit once the deploy is
  live and:
  - `settle` has run, where the deploy has a record, whatever its result, as
    settle is the board's bookkeeping;
  - the application's `post-deploy` check has exited 0, or the commit has no
    `post-deploy` hook.

  `--check` leaves the tag as it is.
- **`turpin rollback`** moves the tag to the commit production now runs, once
  the rollback is done. It reads the commit from the host's state, with
  `hosts.host_status`'s `current` and that alone, since the host's result
  does not carry it: the read of
  [*Which release production runs*](#which-release-production-runs), except
  that a `current` with no record still names its commit.
  - It moves the tag where the rollback is *done* or *done with errors*
    (exit 3).
  - It leaves the tag where:
    - the rollback was refused, because production is unchanged and the tag
      still names it;
    - its restore failed, because what production runs is unknown until
      `turpin rollback ENV` ends the restore;
    - it was interrupted after it began
      ([a Ctrl+C in a rollback](#when-the-tag-stays) says what is shown).

#### The message

The tag's message is one `key: value` per line: `action` (`deploy` or
`rollback`), `deployed` (the time, UTC, ISO 8601), `version` (only where the
deploy has one), `commit` and `image NAME` with each image's digest:

```text
action: deploy
deployed: 2026-12-11T10:00:00Z
version: 0.10.2
commit: 0123abcd0123abcd0123abcd0123abcd0123abcd
image server: sha256:1111111111111111111111111111111111111111111111111111111111111111
image web: sha256:2222222222222222222222222222222222222222222222222222222222222222
```

#### The move

The move is `git tag -f -a` and a forced push of that one ref,
`git push --force --no-follow-tags origin refs/tags/deployed/production`, by
the controller's git credential; like the move's other git calls, it holds a
Ctrl+C until it returns ([interruption](#interruption)). It moves only
`deployed/production`, and is spent once `origin` holds the new tag. A push
that fails, or is interrupted, may have landed, so the move is, in order:

1. make the local tag;
2. push it;
3. where the push failed or was interrupted, ask `origin`;
4. put the local tag back, where `origin` is not known to hold the new tag;
5. say the result:
   - where `origin` holds the new tag, the move is done;
   - where it is not known to, the warning says what `origin` holds, or that it
     could not be read;
     - where the local tag cannot be put back, the warning says so and gives
       the `git fetch` that makes it agree with `origin`.

The tag is the controller's, so it is moved from the checkout `turpin` runs in
([which checkout](#which-checkout)); the failure, limits and credential
answers are in [§13](#13-non-functional-design).

#### The name and the run log

The name is a setting (`settings.DEPLOYED_TAG`); `scripts/board/repo.py` holds
a copy of the name and `scripts/board/pin.py` the pattern `deployed/*`, which
tests tie to the setting. The run log records:

| Event | When |
| --- | --- |
| `deployed-tag` | the tag moved |
| `tag-held-back` | the check did not pass or could not run, so the tag was not moved |
| `check-failed` with `name: deployed-tag` | the push or another git step failed, or the operating system failed the move |
| none | the commit not in this checkout, the host's state unread, no `current`, a rollback interrupted, a host call's outcome unseen, a Ctrl+C (the move may have landed) |

#### When the tag stays

- **A failure is a warning** and the deploy or rollback stands, with the exit
  its other steps give. It is one of:
  - the check did not pass, exit 75 *not yet* included, or could not run:
    git failing where it looks for the commit's hooks or exports them is a
    warning that the check could not run, and holds the tag back;
  - the push failed, or git or the operating system failed the move;
  - the commit is not in this checkout (the warning says to run
    `git fetch origin`);
  - the host's state could not be read, or reports no `current`;
  - a rollback was interrupted after it began and then done or done with
    errors (*A Ctrl+C in a rollback*).

  The warning says the tag was left where it was or, where `origin` could not
  be read after a failed push, that the tag may have been left where it was,
  and gives the *hand commands*. Whoever ran `turpin` moves the tag with them,
  from the application's checkout, by:

  1. where the commit is known and the host call's outcome was not seen,
     running `turpin status ENV` and stopping unless it shows that commit
     running; where it shows the deploy live and the deploy has a record,
     running `turpin settle VERSION` first, since the tag moves after settle.
     Where the commit is unknown, taking `COMMIT` from what `turpin status ENV`
     shows;
  2. running the application's verification; where it fails, stopping, since
     the tag stays where it was until it passes;
  3. making the tag, the message going in by `printf` so that no editor opens
     (the form; the warning prints the full command):

     ```bash
     printf '%s\n' 'action: ACTION' 'deployed: TIME' 'commit: COMMIT' | git tag -f -a -F - deployed/production COMMIT
     ```

  4. pushing it, as in *The move*:

     ```bash
     git push --force --no-follow-tags origin refs/tags/deployed/production
     ```

  The placeholders are:
  - `ACTION`: `deploy` or `rollback`;
  - `TIME`: the time, UTC, ISO 8601;
  - `COMMIT`: the commit the tag was to name (production's after a rollback).

  The commit is unknown where:
  - the host's state could not be read;
  - the host reports no `current`;
  - a rollback was interrupted, or its host call's outcome was not seen.

  In those cases the warning names `turpin status ENV`, which shows the
  commit, and says to replace `COMMIT`, in the message and as the tag's target,
  with the commit it shows, and to add the version and image lines. Otherwise
  the warning's command carries the commit and every line of *The message*.
  `deployed.py` owns that wording.
- **A Ctrl+C** during the move, which includes its look for the commit in this
  checkout, exits 130. The message carries:
  - that the deploy is live (or the rollback done);
  - `git ls-remote origin refs/tags/deployed/production`, to see where the
    tag is;
  - the hand commands, for where `origin` lacks the new tag;
  - that the local tag is put back, unless it could not be;
  - where the local tag could not be put back, the `git fetch` that makes it
    agree with `origin`;
  - what settle or the host left to do.

  Two cases differ:
  - a first move interrupted before the tag is made leaves no tag;
  - a second Ctrl+C that arrives while the local tag is put back loses the
    put-back's outcome, so the message says the local tag could not be put
    back, whichever path led there (an interrupted push or a failed one).
- **A Ctrl+C in a rollback** depends on whether the host's rollback holds its
  lock ([interruption](#interruption), item 3):
  - a Ctrl+C the host reads while it waits for the lock, in the first attempt,
    leaves nothing changed: `turpin` exits 130 with "nothing changed; run
    `turpin rollback ENV` again", and says nothing of the tag;
  - a Ctrl+C that ends the call as an interruption with its outcome unseen (a
    repeat after a blip that ends in the host's interruption) exits 130 with a
    message that the call may have reached the host, the tag not moved, and the
    hand commands with the placeholder `COMMIT`. An `ssh` error after a Ctrl+C
    goes by *The host call's outcome unseen*;
  - once the host holds the lock, it runs the rollback to its end and
    `turpin` exits by the host's result. Its message says the interruption
    came after the rollback began, kept alongside what the host's result
    gives:
    - done: a warning that the tag was left where it was, with the hand
      commands, exit 0;
    - done with errors (exit 3): the host's error is kept, with the same
      warning, exit 3;
    - a failure (the host refused after it held the lock, or the restore
      failed): that failure, its exit and the text that the interruption came
      after the rollback began, with nothing of the tag, as a failure without
      a Ctrl+C says nothing of it; where the failure is also one whose outcome
      is unseen, *The host call's outcome unseen* gives the end;
  - a refusal of the first attempt before the host held the lock (the lock
    held by another run, the layout check, the request's validation) is only
    that refusal.
- **A Ctrl+C then an `ssh` blip**: a host call whose Ctrl+C ends in a lost
  connection is retried under the same request ID
  ([§6](#interruption), item 5), and the run ends by the retry's result, which
  is the result of a run that was not interrupted: a deploy or rollback that
  the retry completes ends exit 0 with the tag moved. Where the retries run
  out, *The host call's outcome unseen* gives the end. A Ctrl+C in the wait
  between two attempts ends the run at once with no retry, and as the call may
  have reached the host, *A Ctrl+C elsewhere* gives its end.
- **The host call's outcome unseen**: on production, a deploy or rollback
  whose host call ends with what the host did unseen keeps its error and exit
  and adds the warning that the tag was left where it was, with the hand
  commands, with or without a Ctrl+C before it. The outcome is unseen where:
  - the retries run out, the connection lost or timed out (exit 75);
  - the unexpected `ssh` failure (exit 255 with no known cause, exit 70), which
    is not retried;
  - an attempt after the first, a repeat after a blip, ends in the host's
    interruption (exit 130), a refusal (its own exit, for example the lock wait
    limit, exit 75, or a request already running) or any other failure, since
    it does not tell what the first attempt did.

  The message says that the host's outcome was not seen, or that the call may
  have reached the host, and step 1 of the hand commands names `turpin status
  ENV` to see what it holds. It never says that nothing changed or that the
  change is not live.

  **Where a rollback's error is both unseen and after the interruption**, the
  environment decides the message:
  - on production, the error's message with the earlier-attempt note
    ([§6](#interruption), item 5) where it has one, then the tag's warning;
  - elsewhere, the error's message with that note where it has one, then the
    text that the interruption came after the rollback began.

  These cases say nothing of the tag:
  - a failure of the first attempt that ends by the host's own exit, with or
    without a result;
  - an `ssh` error of the first attempt that shows the call never connected:
    the key refused, the host key refused, the name not found (a refused
    connection or a connect timeout is a blip, and counts as unseen once the
    retries run out);
  - a non-production run, `--check`, `build` and `promote`.

  The hand commands are those of *A failure is a warning*, whose step 1 says
  when to run them; a rollback's carry the placeholder `COMMIT`.
- **A Ctrl+C elsewhere** in a production run, once the call may have reached
  the host and is not retried after a blip (*A Ctrl+C then an `ssh` blip*),
  leaves the tag where it is and says so, with the hand commands. A Ctrl+C
  before the host call says nothing of the tag, and nor do three other cases:
  - a Ctrl+C the host read and undid;
  - an interrupted `--check`;
  - a deploy's Ctrl+C whose host call then ends in the host's own error (the
    change not live, or restored), which gives that error alone.

  For each command, the Ctrl+C that says the tag was left is:
  - for `turpin deploy`, one at any of these moments:
    - where the call may have reached the host;
    - after the deploy went live;
    - during settle;
    - while it records the releases [taken out](#valid-releases);
    - during the check.

    The commands are the deployed commit's, and step 1 of the hand commands
    says when to run them;
  - for `turpin rollback`, one while it records the withdrawn
    releases, whose commands carry the commit; and one during the read of the
    host's state after the rollback, which the
    rollback holds until the read returns and then honours: the tag is not
    moved, and the message says the rollback is done and carries the
    placeholder `COMMIT` in its commands. A read retried after a blip ends by
    the retry's result, and a read that then fails ends as the warning that the
    host's state could not be read, so the Ctrl+C is not honoured in those two
    cases. *A Ctrl+C in a rollback* gives the rest.

  Every message of a Ctrl+C elsewhere keeps what an earlier step left to do.

#### Reading the tag elsewhere

- **In another clone**, run:

  ```bash
  git fetch origin +refs/tags/deployed/production:refs/tags/deployed/production
  ```

  A plain `git fetch --tags` refuses the moved tag (`would clobber existing
  tag`, exit 1); `gitrepo.py`'s `fetch_tags` fetches the whole `deployed/`
  folder this way itself, before its `git fetch --tags`.
- **It is no release tag.** Every reader of release tags lists by
  `tag_prefix` and `history_prefixes`, and a prefix that `deployed/production`
  begins with, or an empty one, which lists every tag, would list it. Turpin's
  profile reader refuses both; Tile Lite Elite's `v` and `prod-` are accepted.
  The board model's reader refuses them too
  ([docs/1.1](../../../../docs/1.1-programme-tooling.md), the board profile
  row). `scripts/board/pin.py` excludes
  `deployed/*` from the tags that keep a pin on purpose
  ([docs/1.1](../../../../docs/1.1-programme-tooling.md#two-kinds-of-tooling)).

### Valid releases

The rule is
[docs/1.2](../../../../docs/1.2-change-lifecycle.md#making-a-release-then-deploying-it)'s
third: no release loses an earlier one. `validity.py` answers it from git
alone.

- **Contained**: a commit contains a version where any tag of that version, of
  the release prefix or a history prefix, is the commit or its ancestor. One
  of a version's two tags is enough: Tile Lite Elite's `v0.10.1` is off `main`
  and its `prod-0.10.1` is on it.
- **Live**: the releases that the commit production runs contains. The commit
  may be a build with no record.
- **Withdrawn**: the one state recorded. A withdrawn release has an annotated
  tag `withdrawn/VERSION` on `origin`, at the release's commit, whose message
  holds `withdrawn` (the version), `declared` (the time, UTC, ISO 8601) and
  `reason`. The release's own tag and record stay as they were made. Turpin
  never removes the tag. Whoever makes the application's releases
  ([docs/1.7](../../../../docs/1.7-roles-and-responsibilities.md#when-the-owner-does-not-answer))
  undoes one made by mistake with
  `git push origin :refs/tags/withdrawn/VERSION`, and `fetch_tags` then drops it
  from each checkout.
- **Valid**: a release that contains the commit production runs, and so every
  live release, and is not withdrawn. This is worked out each time.

A release is withdrawn in one of two ways:

| When | Which releases | Recorded by |
| --- | --- | --- |
| production goes back, by a rollback or `--downgrade` | every release contained in the commit production ran and not in the one it runs now, including one that shipped only inside a later release | `turpin deploy`, after settle and before the `post-deploy` check, whatever either gives; `turpin rollback`, where it is *done* or *done with errors* |
| whoever makes the application's releases decides to replace or abandon it | the one named | `turpin withdraw VERSION REASON` |

Validity is judged by containment and not by version, because an emergency's
version is above every release made before it (the *version spent once* gate).
For example, where 0.12.0 waits and the emergency 0.12.1 is deployed, 0.12.0
does not contain 0.12.1, so it is not valid. Where 0.12.1 is then rolled back,
0.12.1 is withdrawn and 0.12.0 is valid again.

| Case | What happens |
| --- | --- |
| a deploy goes forward, to a commit that contains what production ran | nothing is withdrawn, and `origin` is not asked |
| a deploy failed and was restored, or a rollback ends one that was killed part-way | nothing is withdrawn, because production runs what it ran |
| a rollback's restore failed | nothing is withdrawn until the rollback that ends the restore |
| an emergency waits, and a release that waited with it is deployed in its place | the emergency is not valid while that release is live |
| `--downgrade` is given for a withdrawn release | it passes where the release does not contain what production runs, because that goes back; otherwise the deploy's gate refuses it |
| a release that waits contains a rolled-back one | it stays valid, because it can carry the fix |
| the running release is itself withdrawn, as after a rollback onto it | `turpin release` still requires it, by its commit, because the deploy's gate would refuse a release without it |
| a withdrawn release's commit is wanted in production | it goes by its full SHA with `--unrecorded REASON` |
| the previous deploy is a withdrawn release | `turpin rollback` goes to it all the same: a rollback has no *valid release* gate |
| production has no `current` | for a deploy nothing is live, so every release is valid unless withdrawn; `turpin release` takes the release that `/health` reports as running ([which release production runs](#which-release-production-runs)) |
| this checkout lacks the commit production runs | the deploy's gate refuses without `--downgrade`, because containment cannot be told |
| a second deploy starts while the first waits for the lock | the gate reads production once, before the lock, so the second is not seen |
| a release is resumed after its tag was pushed | the *contains releases* gate passes, because it passed before the tag |
| the tags cannot be fetched from `origin` | a release and a production deploy go on by this checkout's tags, and say so |

`turpin rollback` reads the host's state before the rollback, for the commit
that production is leaving, and says so first, because a host that does not
answer holds it up for the read's three attempts
([interruption](#interruption)). Where that read fails, the rollback goes ahead.

A Ctrl+C during a read of production's state ends the command with nothing
changed, however the read ends:

- in `turpin rollback`, before the rollback is sent;
- in `turpin deploy`, at the *valid release* gate.

**A failure to record is a warning**, because the deploy or rollback has
already happened. The tags are fetched first, and a fetch that fails is such a
failure. The warning names each release left and the `turpin withdraw`
command that records it, or `VERSION` in place of the release where the
releases are not known. Until it is run, nothing refuses a deploy of a
rolled-back release.

These cases also give the `turpin withdraw` command to run:

- a Ctrl+C while recording, which exits 130 and names the releases as the
  warning does;
- a production deploy that takes a release out, interrupted after it went live
  or during settle, or whose outcome was not seen: it names the releases as the
  warning does, and the last says to run the command only where production runs
  the new commit;
- a production rollback interrupted after it began, or whose outcome was not
  seen, which gives `VERSION` in place of the releases.

## 10. The release and its record

The release step ([stages](#stages), stage 5) puts what cannot be undone last:

1. every release gate ([§9](#9-gates-and-checks)), then the owner's
   confirmation;
2. copy each image by digest to releases as `VERSION-IMAGE`, on the copier
   ([the registry adapter](#the-registry-adapter)); a same-digest copy is a
   no-op, another digest refuses;
3. push the record as a scratch image `VERSION-record`;
4. push the annotated tag `vVERSION`, whose message is the record, with
   `--no-follow-tags`, as every tag push is. **The version is spent here**,
   the release's [pivot](#errors-results-and-the-pivot), once `origin` holds
   the tag: a push that fails or is interrupted deletes the local tag again,
   and a rerun that finds the tag only here pushes it before it resumes at 5;
5. the GitHub Release, notes from the previous release tag of any prefix lower
   than this release's own ([§4](#4-github-integration)), on a resume too;
6. bump `main` to the next patch after the released version, skipped if `main`
   already holds that or higher, with the version-only change `[versions.bump]`
   allows (and the `bump` hook), a subject from `versions.stamp_form` and
   `versions.api`, and push, committing in a worktree of `origin/main` with
   its submodules initialised, so the application's hooks run as in the
   owner's checkout;
7. rename the planned release's milestone to VERSION, its description gaining
   `Planned as plan-N`; skipped where that is done already. The milestone gate
   refuses at step 1 where a milestone titled VERSION exists beside the plan. One
   made since makes this step fail, exit 3, until a person empties and deletes it
   and reruns.

The record is made once, at step 1, and kept in the controller's state (the file
`release-VERSION.json` beside the run logs, which keeps `made` across a rerun). Steps
2 and 3 are one `turpin promote`, which copies the images and then pushes the record,
and an error from it before the tag names `turpin release` as the rerun. A rerun
after a failure:

| Failure point | Outcome |
| --- | --- |
| before step 4 | the run stops, exit by type, and nothing is spent; a rerun reuses the images and any `VERSION-record` whose commit, digests, plan and carried packages match, else refuses |
| after step 4 | an error; the later steps still run, exit 3, the message naming the rerun, `turpin release` with the flags of the run (`--expect`, `--commit`, `--emergency`, `--skip-rehearsal`, `--plan`, `--set-aside`, `--confirm`), which resumes |
| a tag with a different record | refuses |
| all steps done | exits 0, saying every step is already done |

Where step 7 could not rename the plan, production's settle does, as
[§12](#12-settling) says.

A rerun that resumes passes the rehearsal gate on the tag's record, even where
rehearsal has since deployed another commit, and does not run the milestone gate
again: the record names the planned release that step 7 renames.

**The retrospective issue.** Once the tag is pushed, `--skip-rehearsal` raises
`Retrospective: VERSION released with rehearsal skipped`, which names the reason
and what was skipped (rehearsal of this commit and its smoke test). An existing
issue with that title prevents a second; failing to read or raise it exits 3.
`--emergency` raises none.

**The record** is JSON, version 1. Tags without a JSON message (`v0.10.1`,
every `prod-*`) predate the tool; the table of callers below says what each
reader does with one, and with an unknown version.

**Where the record is kept.** The same JSON is kept in three places:

| Copy | Written | Read by |
| --- | --- | --- |
| the message of the annotated tag `vVERSION` | step 4, by the controller | `record_of_tag` in `gitrepo.py`, for a deploy by version, `settle`, `status`, `list`, `prune` and a resumed `turpin release`; the board model's carried releases (`tag_record`) |
| `VERSION-record` in releases | step 3, by the copier | `turpin release`, which reuses a record a failed run left there, or refuses one for another commit or other digests |
| the host's deploy directory ([§11](#11-on-the-host)): the `record` field of `meta.json`, and `record.json` | at each deploy, from the deploy request | `turpin-host status` reads `meta.json`, and through it production's current record for [Which release production runs](#which-release-production-runs); no tool reads `record.json` |

`record_of_tag` takes a tag name, after its caller has run `git fetch --tags`,
and calls the board model's `repo.tag_record`, the one parser of a record:

1. It reads the tag's message with
   `git tag --list vVERSION --format='%(contents)'`.
2. It answers *no record* for a message without a `record` field (a tag that
   predates the tool), and *unknown version* for a record version this tool
   does not know.
3. Otherwise it returns the `ReleaseRecord` ([domain model](#domain-model)).

What a caller does with each:

| Caller | No record | Unknown version |
| --- | --- | --- |
| a deploy by version | production refuses; another environment deploys the tag's commit from candidates | refuses |
| a resumed `turpin release` | refuses | refuses |
| a release's carried releases (the board model's `tag_record`) | a release with no record, under the range rules below | refuses |
| `settle` | settles nothing and exits 3, warning that the tag has no record it reads | settles nothing and exits 3, warning that the tag has no record it reads |
| `status` | passes over the tag | passes over the tag |
| `list` | lists the version as `(history: no record)` where none of its tags has a record; a tag whose suffix is not a semver version is not listed | lists the version as `(a record this tool does not read)` where no other tag of it has a record it reads |
| `prune` | counts the tag's own date toward the newest release, and treats none of its candidates as released | counts the tag's own date toward the newest release, and treats none of its candidates as released |

In a deploy by version, the controller takes the commit and the digests from
that JSON and sends the record in the deploy request; the deployer pulls only
the images.

```json
{
  "record": 1,
  "application": "tile-lite-elite",
  "version": "0.10.2",
  "commit": "full SHA of the application's commit",
  "images": {"server": "sha256:...", "web": "sha256:..."},
  "made": "2026-11-02T19:04:00Z",
  "rehearsal": {"environment": "rehearsal", "deployed": "2026-11-02T18:40:00Z", "smoke": "passed"},
  "emergency": null,
  "rehearsal_skipped": null,
  "set_aside": [{"gate": "milestone", "reason": "..."}],
  "tool": {"programme": "the programme commit the application pins"},
  "plan": "plan-12",
  "carries": {"work_packages": [555, 556], "issues": [],
              "confirmed": [{"number": 556, "reason": "..."}], "parts": [{"number": 560, "reason": "..."}],
              "releases": [{"version": "0.10.1", "work_packages": [555], "issues": [], "dropped": []}]}
}
```

`carries` lists what production gains:

- `work_packages`: the planned release's packages once the gate passed or was
  set aside, and those of `releases`;
- `confirmed`: the planned packages a person confirmed, with the reason. They are
  in `work_packages` as well;
- `parts`: the packages a person confirmed may ship in part, with the reason.
  They are not settled as this release's. One is in `work_packages` too where it
  is a fix to a package that an earlier release here carries, and the list holds
  the earlier releases' parts that no release has since delivered;
- `issues`: those of `releases`, which older releases carried. This release adds
  none, because a plan holds work packages only.

`plan`, `parts` and the form of `confirmed` are additions a reader of record
version 1 passes over; a `confirmed` that lists numbers is an older record's.

The range:

- It starts at the release production runs
  ([Which release production runs](#which-release-production-runs)), not the
  nearest tag, so an undeployed earlier release is carried too. If that cannot
  be read or has no tag the milestone gate refuses; a first release takes the
  whole history.
- `releases` has one entry per other valid release in the range: the items its
  record carried, less those that later commits in the range revert (`This
  reverts commit <sha>.`, short SHA too; both commits are left out). `dropped`
  lists those: an item that a commit of that release delivered, or named, where
  that commit is reverted since and no commit delivers, or names, it now. One
  that this release carries itself, or another in the range does, is not dropped. A
  commit made after that release and reverted takes nothing from it. Each entry also has the `plan` its
  release was made from, where its record has one.
  - Reverts count by parity: a revert of a revert keeps the change, a third
    leaves it out; a revert of a commit outside the range has no effect.
  - A cherry-picked revert, naming the original's SHA, is not matched: a stated
    limit.
- A release in the range with no record has its milestone's open items stand for
  it: those an unreverted commit in the range names (or whose parent it names)
  are carried, the rest `dropped`.
- For each dropped item the release says, as a check,
  `#N is in 0.10.2 but not carried by 0.10.3`.

`set_aside` lists each `--set-aside` gate with its reason, and is empty where
none was. `rehearsal.deployed` is the last finished rehearsal deploy of these
digests, from the rehearsal host's state; its `smoke` is `passed` when the host
recorded the time the deploy finished (`deployed` in `meta.json`, written with
`smoke`). The owner's judgement that rehearsal
passed is step 1's confirmation; the tool reads no test report.

## 11. On the host

```text
/var/lib/turpin/APP/ENV/
  .env                  the host's own settings: registry address, login settings, keys, limits
  lock                  flock, held to the end of a deploy or rollback; `lock` may share a path across environments
  state.json            the host's record, below, replaced whole by rename
  process.PID           the process's own record, the boot ID and its start time; written first by every `deploy` and `rollback`, a waiting one and `--check` included, by rename as `state.json` is, so cleanup never reads a partial file; the writer then sets the trap that removes it on exit
  note.PID              the request's notes for its result, made at the request's start; removed on exit by the same trap
  request.PID           the request line, written when `turpin-host` has read it, `--check` and a waiting request included; `TURPIN_REQUEST` names it, which the payload steps read; removed on exit by the same trap
  interrupted.PID       written by the request's watcher when its input ends; removed by that request
  payload.PID/          the unpacked payload, a folder made at a deploy's payload step, after the lock, `--check` included; removed on exit by the same trap
  holder.PID            written at step 4 of the order in *The run folder*, by the request that holds the lock and runs, `--check` excepted; records nothing; removed on exit by the same trap
  deploys/<n>/          per deploy:
    turpin.env           images by digest
    meta.json             the deploy's facts: SHA, version, images, role, the project, the lock, the record, the source, joined files, host files or not, the `workload`; the time `smoke` passed (`deployed`) and its result, added then
    running               a `service` workload's running containers, one id a line, taken before `save-state` (a first deploy's restore starts them again); not written for `jobs`
    host_files_before.json the deploy's host files that were on the host before it installed any, and `host_files_old/` a copy of each (a first deploy's restore puts them back, at the allowlisted mode, through root-ops)
    compose-up            present once `compose up` was started (a first deploy's restore runs `compose down` only then); not written for `jobs`
    payload/              the payload as built, with the commit's `profile.json`, the hooks and the host files
    record.json           the record, if any
    the joined files, at their own paths
```

```text
/var/lib/turpin-run/APP/ENV/   the run folder (see its own section)
  current.env           a copy of `current`'s `turpin.env`
  state                 one line, a copy of `state.json`'s `state`
```

**`state.json` is the host's whole record**, and every change to it is one write
of a new file renamed over the old, so a kill or a reboot leaves either the old
record or the new one, never a mix. A state folder with no `state.json` but a
`state` file or a `current` link, the layout of the Bash `turpin`, is refused by
every `turpin-host` command that reads the state folder (`deploy`, `rollback`,
`status` and `allowlist`), exit 2, naming it, since nothing says what it ran;
the owner clears it by hand. It holds:

- `state`, a row of the state table below, with the step reached and, under
  `changing`, the command that wrote it, `changing: deploy STEP` or
  `changing: rollback STEP`;
- `current` and `previous`, the deploy numbers of the last finished deploy and
  the one before it, either absent;
- `pending`, the deploy number under way, or absent;
- `target`, under `changing` and after a failed restore, the deploy number the
  change moves to: `pending`'s for a deploy, `previous`'s for a rollback;
- `rollback_from`, under `changing: rollback`, the `state`, `pending` and
  `target` the rollback found, which a refused rollback writes back; absent
  otherwise;
- `installed_host_files`, the host files `current` installed, each `dest` as
  expanded for the environment;
- `last_request`, the last deploy's or rollback's `request_id` and outcome (*the
  last request*, below).

For a `service` workload, Compose runs with a fixed project name (volumes
persist), `--project-directory` the deploy's folder, `--env-file` the host's
`.env` then `turpin.env`, the deploy's joined compose files, `--no-build`.
These arguments are made in one function, which the deploy's own `compose`
calls, each hook's `TURPIN_COMPOSE` ([§8](#8-profile-and-hooks)) and
`turpin-host compose` all use. A compose file names images
`${TURPIN_IMAGE_SERVER:-acme-server}` with `pull_policy: never`; the builder
uses it with its `build:` blocks. A deploy's project name, lock and
workload are kept in its `meta.json`, so a command outside a deploy runs as the
deploy did; each step of a deploy acts as the workload of the deploy it applies
to, and a restore or a rollback as that of the deploy it ends on; where it
leaves a `service` deploy for a `jobs` one, it runs `compose down` for the one
it leaves.

**`turpin-host compose APP ENV ARGS...`** runs Compose against `current`'s
folder with those arguments, for an operator or an application's script (to apply
a changed `.env` with `up -d web`, or reset an environment with `down -v` then
`up -d`). It takes the environment's lock, the one `current`'s `meta.json`
records, and holds it while Compose runs, so it never overlaps a deploy; the
lock held refuses at once. It refuses, exit 1, where there is no `current`, and
for a `jobs` workload, which has no compose file and nothing to run. It is the deploy
user's, as Docker is, and so adds nothing to `root-ops` or the `sudo` rule.

**A deploy's steps** (gates in [§9](#9-gates-and-checks)), steps 3 to 9 each
writing their step to `state.json`:

1. take the lock, read `last_request` and re-sync the run folder, in the order
   [The run folder](#the-run-folder) gives;
2. check the state against [§9](#9-gates-and-checks)'s state gate;
3. pull every image by digest, within `pull_timeout`;
4. take the payload out of `payload_image`;
5. check that every `required_hooks` hook is present and executable, then, where
   `host_files` is true, that every host file is on the allowlist
   ([§9](#9-gates-and-checks)); run `pre-deploy`;
6. record the next deploy number, one above the highest folder in `deploys/`
   (1 where there is none), as `pending`, then write its folder, `meta.json`
   last. An error in this step removes the folder and `pending`. A folder that
   a deploy which did not finish left is kept, for step 10's prune. From here
   every hook is told `TURPIN_DEPLOY` ([§8](#8-profile-and-hooks));
7. record `changing: deploy` with `target` `pending`'s number; for a `service`
   workload, write `running`, the ids of the project's running containers; run
   `save-state`; run `migrate`;
8. install `pending`'s host files where `host_files` is true ([which
   environments](#host-files-per-environment)): copy with modes,
   `systemctl daemon-reload`, enable and restart units marked `enable`, as root
   through `root-ops`. A host file in `installed_host_files` that `pending`
   lacks is removed. Before the first is installed, the host files that already
   exist are written to `host_files_before.json` and copied to `host_files_old/`,
   and for each such unit marked `enable` whether it was enabled and whether it
   was running is written to `host_units_before.json`;
9. for a `service` workload, mark `compose-up`, then run `compose up` from
   `pending`'s folder; a `jobs` workload runs nothing. Then check the images as
   [§9](#9-gates-and-checks)'s exact-bytes gate says, run `smoke`, and add the
   time `smoke` passed (`deployed`) and its result to `pending`'s `meta.json`;
10. the pivot: write `current.env`, then one write: `previous` becomes
    `current`, `current` becomes `pending`, `pending` and `target` are
    cleared, `installed_host_files` becomes `pending`'s, the state `finished`;
    then prune images under the registry address, keeping those of every
    environment's `current`, `previous` and `pending` on the host and of
    every live request's `request.PID` (local images are untouched), and this
    environment's `deploys/<n>` folders other than current and previous. A
    pruned folder keeps only its `meta.json`, which holds the whole record and
    is under a kilobyte, and one without a `meta.json` is removed, so the host
    keeps the history of what it tried: which commit, version and record, and
    when `smoke` passed, if it did.

**Step 10 is the deploy's [pivot](#errors-results-and-the-pivot).** A failure
before it stops the deploy and exits by its type, after the restore where one
runs. A failed prune after it is an error, exit 3, and the deploy stands. Until
the pivot, `current` is the last finished deploy, so a restore never needs to
know how far the deploy got.

**The state table.** A deploy the host sees stop (an error, a refusal, an
interruption) never leaves `preparing` or `changing`: before step 7 it writes
back the state it found, and from step 7 on it restores. Only a kill or a
reboot leaves a deploy's `preparing` or `changing`; a rollback's `changing` is
also left by its own failure, on purpose, so that it is run again.

| State | Written | What runs | A new deploy | `turpin rollback` |
| --- | --- | --- | --- | --- |
| none | before a host's first deploy | nothing | runs | refuses, naming the fallback |
| `preparing: STEP` | at steps 3 to 6 | `current`, untouched, or nothing on a first deploy | runs, numbering past `pending`'s folder | switches to `previous`, clearing `pending`, or refuses, naming the fallback, where there is no `previous` |
| `changing: STEP` | at steps 7 to 9, and by a rollback before its last step | part `current`, part `target` | refuses, naming `turpin rollback ENV` | for `changing: deploy`, a restore; for `changing: rollback STEP`, the rollback again from STEP |
| `finished` | at the pivot | `current` | runs | switches to `previous`, or refuses, naming the fallback, where there is none |
| `restored` | by a restore, or by a rollback that finished | `current` | runs | as from `finished` |
| `failed, no previous deploy` | by a first deploy's restore | nothing | runs | refuses, naming the fallback |
| `failed: the restore did not complete` | by a restore that failed, keeping `pending` and `target` | unknown | refuses, naming `turpin rollback ENV` | the restore again, a first deploy's where there is no `current` |

**A restore** returns the host to `current`:

1. run `restore-state`;
2. install `current`'s host files, removing those `pending` installed that
   `current` lacks;
3. run `compose up` from `current`'s folder, for a `service` workload; for a
   `jobs` one, where `pending` is a `service` deploy, run `compose down` for
   its project;
4. write `current.env` from `current`'s `turpin.env`, then one write: `pending`
   and `target` cleared, the state `restored`.

On a host's first deploy, with no `current`, there is nothing to go back to, and
what was on the host before the deploy stays. A restore runs `restore-state`, then:

- for a `jobs` workload, which wrote neither `compose-up` nor `running`, does
  neither of the next two, as it ran no container: nothing was replaced and
  nothing was stopped;
- where `compose-up` is marked, runs `compose down` for the project: the deploy's
  `compose up` ran and may have replaced the containers in place, so the old
  server is gone and the application's own way back, the fallback, brings it back;
- where it is not, starts again each container `running` lists (`docker start`;
  one already running is untouched, one gone is left), since `save-state` may have
  stopped the old server and the deploy never replaced it. Nothing is brought
  down;
- removes the host files `pending` installed that were not in `host_files_before.json`
  (stopping and disabling an enabled unit first), then puts back, from
  `host_files_old/`, the content of each that was there and `pending` overwrote, runs
  `systemctl daemon-reload`, and returns each such unit to the enabled and running
  state `host_units_before.json` holds. Where the deploy stopped before step 8 there
  is no `host_files_before.json` and every file is as it was;
- removes `current.env` where it exists, as no deploy was finished. Then,

in one write, clears `pending` and `target` and marks the state
`failed, no previous deploy`, naming the fallback (`[turpin].fallback`). A
restore that fails, either kind, marks `failed: the restore did not complete`.
A restore stops at its first failed step, so it never starts `current`'s
build on data that was not restored.
Neither removes `pending`'s folder, which step 10's prune cuts down like any
other.

**Rollback** moves the host to `previous`. It follows
the order [The run folder](#the-run-folder) gives and acts by the state table;
from `finished`, `restored` or `preparing` its steps are:

1. record `rollback_from` (the `state`, `pending` and `target` it found), set
   `target` to `previous`'s number, and write `changing: rollback 2`;
2. run `restore-state`, then write `changing: rollback 3`;
3. install `previous`'s host files, removing those in `installed_host_files`
   that `previous` lacks, then write `changing: rollback 4`;
4. run `compose up` from `previous`'s folder, for a `service` workload; for a
   `jobs` one, where `current` is a `service` deploy, run `compose down` for
   its project; then write `changing: rollback 5`;
5. write `current.env` from `previous`'s `turpin.env`, then one write:
   `current` becomes `previous`, `previous`, `pending`, `target` and
   `rollback_from` are cleared, `installed_host_files` becomes `previous`'s,
   the state `restored`.

A second rollback then refuses, as does one with no `previous`, naming the
fallback ([§8](#8-profile-and-hooks)). A rollback that fails:

- **At step 2, with `restore-state` exiting 1**: nothing has changed since
  the rollback began, so the host writes `rollback_from` back as the state,
  `pending` and `target`, and the rollback ends `refused`, exit 1, with the
  release that was live still running. A write-back that fails leaves
  `changing: rollback 2`; where the host also cannot record the outcome,
  `last_request` stays `running` and the host exits 70, naming the state
  folder. `turpin rollback ENV` then tries again.
- **Otherwise, or killed part-way**: it leaves `changing: rollback STEP`, and
  `turpin rollback ENV` resumes at STEP. It runs `restore-state` again only
  where STEP is 2. A failure of step 1's write of `state` leaves the state as
  found, with nothing to resume ([The run folder](#the-run-folder)).
- **From `changing: deploy`**: it is a restore and ends as a restore does, with
  `restore-state`'s exit 1 a failure like any other.

**Every step is safe to run again** on what an earlier run left, so a rerun
needs no record of how far the last one got: root-ops counts an `rm` of a file
already absent as done, an `install` rewrites the file whatever is there,
`compose up` converges on its folder, and each hook must be safe to repeat.

**The last request.** `turpin-host deploy` and `rollback` read and write
`state.json`'s `last_request` only while they hold the lock, so one request at a
time uses it. After step 1's cleanup, the host reads it;
[The run folder](#the-run-folder) gives the order of what follows. A process ID
is *live* where its `process.PID` exists, the process exists, and the boot ID
and start time match that file's record; cleanup reads this. A request is live
where its `holder.PID` exists and its process ID is live; `turpin status` reads
this, so a waiter, which has no `holder.PID`, is never shown as running. Given
a request whose `request_id` is the last one's, the host acts on its outcome:

| Outcome | Written when | The repeat |
| --- | --- | --- |
| `finished` | the request passed its pivot (a deploy) or ran to its end (a rollback); the exit is kept: 3 where the prune or the run folder's `state` write failed, recorded as 0 where an interruption or a dropped connection stopped it | answered with the recorded result, running nothing |
| `failed` | the request stopped on an error, or its restore failed | answered with the recorded result, running nothing |
| `refused` | a gate refused it after the lock was taken, `smoke` included, or a rollback's `restore-state` refused it ([§8](#8-profile-and-hooks)), and any restore succeeded | answered with the recorded result, running nothing |
| `interrupted` | an interruption, a dropped connection or a hook's *not yet*, with no `--wait` or past its limit, stopped a deploy before its pivot, and what it changed was undone | run again |
| `running` | after the re-sync, before the next step; found by its repeat, the request died part-way (a reboot, a kill) | refused, exit 1, running nothing and leaving `last_request` as found, naming `turpin status ENV` for the owner to judge what the host holds |

- Any other request runs as a new one, writing its `request_id` with `running`.
- A deploy's outcome is written in the pivot's write, and a rollback's in its
  final write, so each is in the same write as the state the request ends in;
  rewritten with exit 3 where a prune or the run folder's `state` write after
  the pivot fails. Every other
  outcome is written as the host exits. A host that cannot write an outcome
  leaves `last_request` `running` and exits 70, naming the state folder.
- A rollback's outcome is `finished`, `failed`, `refused` or `running`; an
  interruption leaves a rollback that holds the lock running, so it is never
  `interrupted`. One that finishes leaves the state `restored`, or
  `failed, no previous deploy` where it ran a first deploy's restore. One that
  switches to `previous` and fails is recorded `failed` and leaves
  `changing: rollback STEP`, or is recorded `refused` where `restore-state`
  refused it ([§8](#8-profile-and-hooks)); one that runs a restore and fails
  marks `failed: the restore did not complete`, recorded `failed`.
- A request refused because the lock is held, and any request under `--check`,
  write nothing. Nor does a rollback on a host with no `state.json` write to it
  (it has nothing to hold a record), though its re-sync still corrects a run
  folder that lags; its refusal names the fallback the request carries in
  `fallback` ([§8](#8-profile-and-hooks)), since no payload is on disk to name
  it.
- `last_request` holds `request_id`, `outcome`, `exit`, `result` (the
  `@result` object below) and `gates` (the `@gate` lines the request sent), which
  is all a repeat needs to answer from the record.
- The outcome written as the host exits is by its exit: 0 or 3 `finished`, 75 or
  130 `interrupted`, 1 `refused` where the last stop was a gate or a rollback's
  `restore-state` exited 1 ([§8](#8-profile-and-hooks)) and no restore failed,
  otherwise `failed`. A payload step killed by a signal leaves
  `running`, as a kill of the host does.
- A kill of the host leaves its `process.PID`, `note.PID`, `request.PID`,
  `interrupted.PID`, `payload.PID` and `holder.PID` in the state folder, each
  keyed by process ID. The next `deploy` or `rollback` removes, at step 1,
  every one whose process ID is not live, a file with no `process.PID` beside
  it counting as dead, so a waiting request's `interrupted.PID` stays.
  `turpin-host compose` takes the lock and does not clean up. Before it writes
  `process.PID`, a request removes every file under its own process ID,
  which a reused process ID may have left.
- The host's last line on standard error is `@result` and a JSON object, the
  [result](#errors-results-and-the-pivot) with a `reason` from `model.py`'s
  enumeration: each host stop, its refusals included, has one. `@gate NAME
  RESULT` lines before it are the gates `turpin` logs. Over `ssh` the host's
  standard error is shown after the call ends, except for exit 255.
- `turpin status` shows `pending` as the folder's `meta.json` (commit, version,
  record, when `smoke` passed, [source](#a-builds-source)), not the number (or `deploy N (folder not written)`
  where a kill came before the folder's `meta.json`), and the last request's
  `request_id` and outcome, so that the owner can judge a request left
  `running`.
- `turpin` marks each repeat with `repeat` set, and sends `lock_wait`, the minutes
  the host waits for the lock: the `--wait` limit where the command sets one,
  else 60 for a repeat (`settings.py`'s), and at the limit exit 75. The host has
  no default of its own. The repeat waits for a hook's *not yet* only where the
  command's own `wait` says so.
- A `request_id` is a version 4 UUID, which `turpin` generates once per command
  and the host validates before it takes the lock, so each command has its own
  and a malformed one changes nothing.
- A repeat answered from the record is, for `turpin`, the request's own
  result: after a `finished` deploy with exit 3, `turpin` goes on to `settle`
  on production as it would have.
- A refusal of a rollback is a gate's, exit 1.

**Root-ops and the allowlist.** The deploy user is root-equivalent through
Docker, so these checks guard against mistakes, not against a hostile user; a
non-production host may run any branch's build, as no builder builds a fork.

`turpin host-install`, run by the owner with sudo, writes root-owned files in
`/etc/turpin/APP/` (0755, files 0644) and the one `sudo` rule letting the
deploy user run `turpin-host root-ops` as root:

`turpin host-install ENV` also makes, for an environment,
`/var/lib/turpin/APP/ENV/` owned by the user who runs it (the deploy user), mode
0700, and an empty `.env`, mode 0600, where there is none; it never overwrites
an existing `.env`. It also makes the run folders and their parents
([The run folder](#the-run-folder)). Only root can make the parents under
`/var/lib`.

| File | Holds |
| --- | --- |
| `host_files.allow` | per host file: destination, payload source, mode, unit enabled; a destination with `{env}` has a line for each environment's expansion |
| `ephemeral.prefix` | the `user_prefix` of ephemeral users |
| `installed` | written by root-ops: what it installed |

root-ops reads only those, never the deploy user's state folder.

| Operation | Allowed |
| --- | --- |
| `install` | a regular file, not a link, whose resolved path (`realpath`) is under the application's own deploy folders and is the one source its destination lists, with the allowlist's mode and the caller naming the same; setuid, setgid, sticky and world-writable modes refused |
| `rm` | a file in `installed`; one already absent counts as done |
| `systemctl` | `daemon-reload`, or `enable`, `disable`, `restart` or `stop` of one unit named by an enabled destination's basename, no other argument |
| `useradd`, `userdel` | a name with the prefix recorded for the calling application |

**The allowlist is merged, never replaced.** Rerunning `host-install` writes the
profile's lines and:

- keeps an old line the profile lacks while the current or previous deploy of an
  environment installing host files lists it, so rollback and a dropped unit's
  stop find their entries;
- keys lines by destination, source and mode, so a changed source or mode keeps
  the old line for rollback;
- drops an unused old line: if root-ops installed its file and the profile no
  longer lists the destination, `host-install` removes the file and stops and
  disables its unit. A deploy removes only files its own payload dropped (step
  8); only `host-install` removes the files of allowlist lines it drops, so an
  environment switched to `host_files = false`, which never runs step 8, loses
  its files at the next `host-install` once no deploy lists them;
- reads, as root, `state.json`, and the current and previous deploys'
  `profile.json` and `meta.json` it names, trusted for one decision, which
  lines to keep. It expands each deploy's `dest` with the environment name of
  the state folder it reads before matching it to a line. They never add a
  line; a forged file only keeps one longer.

### The run folder

The *run folder* holds the two files an application's jobs read:

- **Path**: `/var/lib/turpin-run/APP/ENV/`, mode 0755, owned by the deploy
  user, under `/var/lib/turpin-run` (root) and `/var/lib/turpin-run/APP` (the
  deploy user), each 0755.
- **Made by `host-install`**: the two parents and a folder for every
  environment of APP on the host that lacks one, ephemeral ones included. It
  leaves the files of an existing folder alone, and fills a new one from
  `state.json` and the `turpin.env` of its `current` deploy where they exist.
- **Made by `turpin env create`**: the deploy user's own `mkdir` in `APP`, with
  `state` `none`.
- **Removed by**: `turpin env destroy`.
- **`current.env`**: mode 0644; a copy of the `turpin.env` of the deploy that
  is `current`, the lines `TURPIN_IMAGE_<NAME>=REGISTRY/REPO@sha256:...`, one
  per image. The host writes it at every deploy's pivot, and at the last write
  of a restore and of a rollback, from the deploy that is then `current`; a
  first deploy's failed restore, with no `current`, removes it. It is written
  for a `service` workload as well.
- **`state`**: mode 0644; one line, the value of `state.json`'s `state`, `none`
  where `state.json` has no state or there is no `state.json`.

Each file is written to a new file and renamed over the old. The state folder
is 0700 and `state.json` 0600, so the environment's user, which runs an
application's jobs, cannot read them, and a single-file bind mount would not
see a rename.

**The order of the two writes keeps the run folder at least as restrictive as
`state.json`:**

- a move from a state that lets jobs run (`preparing`, `finished`, `restored`)
  into `changing` writes `state` first, then `state.json`;
- every other write of `state.json` that changes `state` is followed by `state`;
- a write that leaves `state` as it is writes no `state`;
- a kill between the two leaves the run folder holding jobs off.

Between a write of `state.json` and the `state` write that follows it, the run
folder holds the earlier value, which is at least as restrictive, since no other
move takes a state that lets jobs run to one that does not.

**`deploy` and `rollback` act in this order:**

1. take the lock, then clean up: remove the files of each process ID that is
   not live;
2. read `last_request`, and refuse a repeat recorded `running`;
3. re-sync the run folder, except under `--check`;
4. write `holder.PID` and `running` for a request that runs, except:
   - a request under `--check`;
   - a repeat refused at step 2 or answered from the record at step 5;
   - a rollback on a host with no `state.json`, which refuses at step 5;
5. act: answer a repeat from the record, or run the steps that follow (a
   deploy's from [§11](#11-on-the-host)'s step 2, the state gate; a rollback's
   by the state table; under `--check`, the gates).

`turpin status ENV --resync` takes the lock and re-syncs, and writes nothing
else. The re-sync rewrites each file that is out of step, `current.env` (from
`current`'s `turpin.env`, removed where there is no `current`) then `state`,
and writes nothing to `state.json`. A request that fails its re-sync wrote no
`running` and records no outcome. Two more requests do not re-sync:

- a request refused because the lock is held;
- `turpin-host compose`, which takes the lock and writes no `state.json`.

The run folder *lags* where it holds a file out of step with `state.json` or
`current`, usually `state` at `changing` after a kill while `state.json` is not
`changing`, which holds jobs off. `turpin status ENV` shows both states and
compares `current.env` with `current`'s `turpin.env`, taking no lock. It tests
whether a request is live ([§11](#11-on-the-host), *The last request*) and
reports each condition that holds, a live request overriding the rest:

- a live request: it shows that a request is running and nothing more, since a
  change under way lags by design;
- no live request and `last_request` `running`: it says the request died
  part-way or could not record its outcome;
- no live request and `state.json` at `changing` or
  `failed: the restore did not complete`: it names `turpin rollback ENV`;
- no live request, `state.json` at `preparing` and `last_request` `running`: it
  names a new deploy, which re-syncs first;
- no live request and the run folder lags, unless `state.json` is at
  `preparing` and `last_request` `running`: it names
  `turpin status ENV --resync`.

`--resync` makes the run folder match `state.json` whatever that holds, and
holds the lock, so no request is under way while it writes. Where `state.json`
is `finished` or `restored`, the owner runs it and not `turpin rollback ENV`,
which would switch to `previous`.

**A failed write of `state` is handled by when it is made:**

- before `state.json`'s write, the request stops, exit 70, naming the run
  folder, with the outcome `failed`:
  - at step 7, as a stop before step 7 does: the host writes back the state it
    found, runs no restore, and nothing a job runs on has changed;
  - at a rollback's step 1: the state is left as found, the rollback having
    changed nothing;
- after `state.json`'s write, from a state that holds jobs off (`changing`, or
  `failed: the restore did not complete`) into one that lets jobs run (the
  pivot of a deploy or rollback, a restore's end, a refused rollback's
  write-back): jobs stay held off, and the host logs an error naming the run
  folder and `turpin status ENV --resync`:
  - a request that would exit 0 exits 3, and `last_request` is rewritten with
    exit 3 as for a failed prune, the outcome staying `finished`;
  - one that exits non-zero keeps its exit;
- after `state.json`'s write in any other case (steps 3 to 6, `changing` to
  `changing`, a move into a failed state, a write-back before step 7): the run
  folder holds a state as restrictive as the new one, so the host logs a warning
  and carries on;
- a failed re-sync stops the request before any other step, exit 70, naming
  the run folder, writing nothing to `state.json`; a failed `--resync` exits 70.

`current.env` is written before the move's write, so a failure or a kill
between them leaves `changing`, which a restore or a rollback ends by writing it
again from the deploy it ends on. A failed write of it at the pivot is a failure
before the pivot, so a restore; a restore whose own write fails ends
`failed: the restore did not complete`.

A `jobs` application's job scripts read this folder
([a jobs application](#a-jobs-application)).

### Host files per environment

- **Default**: `host_files` is true for rehearsal and production only, so each
  environment on a shared host keeps its own files (the *no mutual removal*
  gate, [§9](#9-gates-and-checks)).
- **Expansion**: a `dest` may contain `{env}`, and the host replaces every
  `{env}` in it with the environment's name before the allowlist check and the
  install, so the allowlist and `root-ops` hold the result as a literal path.
  Every environment name, in the profile and for an ephemeral environment,
  matches `^[a-z0-9][a-z0-9-]*$`, so the result holds no `/` or `..`. A name in
  the profile that does not match is a fundamental technical error, exit 2,
  naming the key; one given as a command argument, to `turpin` or to
  `turpin-host`, is a usage error, exit 64, naming the argument. Nothing has
  changed.
- **Example**: Dark Portal's `dp-hourly@{env}.service` becomes
  `dp-hourly@e5.service`, an instance-named unit file, which systemd prefers
  to the template.
- **Source**: the `src` is read literally, `{env}` included.
- **The gate**: where every installed `dest` contains `{env}`, each environment
  installs its own files and the gate lets them all set `host_files = true`, as
  a `jobs` application's test environments do. The set judged is the deploying
  environment's payload and every other environment's `installed_host_files` on
  the host; `host-install` judges the profile as installed and the others'
  installed sets.
- **Lines and schedules**: `host-install ENV` writes a line for the expansion
  of every `{env}` destination for each environment of the profile on ENV's
  host that installs host files, so it keeps every other environment's line. A
  `service` application whose test environments need a schedule keeps it inside
  its Compose project.

## 12. Settling

`turpin settle VERSION` reads the record and acts on exactly what it lists, as
docs/1.2 §2.5 says, parents aside:

| Item | Becomes |
| --- | --- |
| a carried work package (a release milestone holds only Production Release ones) | `Project State` Post-deployment, with a comment starting with `[release].announcement` and the version, so the board recognises it |
| a carried non-project issue | closed as completed, same comment |
| milestone VERSION, and each release's in `carries.releases` | closed. Where the plan any of them was made from still has its own name, it is first renamed, as [§10](#10-the-release-and-its-record) step 7 does, and is listed as left where it cannot be |
| an item of a release in `carries.releases` | the same as a carried item of its kind, with the comment `<announcement><its version>, deployed with v<VERSION>`, unless it has that release's own |
| a `dropped` item still in its release's milestone, which has the plan's name where it was not renamed, and this version's where both releases were made from one plan | comment `<announcement><VERSION> without this (not shipped): ...` then removed from that milestone; state and openness left alone |

**Worked example.** Production runs 0.10.1. 0.10.2 is made with #1 #2 #3 and
never deployed; #2 is reverted on `main`. 0.10.3 carries #1 #3 #4 and `releases`
holds 0.10.2 (`issues` [1, 3], `dropped` [2]). Deploying it settles #4; settles
items 1 and 3 with `Released in v0.10.2, deployed with v0.10.3`; comments on #2
that it did not ship and removes it from 0.10.2; and closes both milestones.

Each action skips what is done, so a rerun is harmless, and settle has no
[pivot](#errors-results-and-the-pivot). A failed action is an error: the others
still run, the items left are named, and `settle`, or the deploy that ran it,
exits 3, the message naming `turpin settle VERSION`.

A tag with no record is a business error (exit 1), raised before any action.
A profile with no announcement, a profile that cannot be read, or a repository
the model cannot name is a fundamental error (exit 2), also before any action.
A board that cannot be reached is a blip (exit 75) where the model says the
failure is transient, else fundamental (exit 2). An interruption lets the action
under way finish, starts none, and names the rerun.

## 13. Non-functional design

- **Capacity.** On Tile Lite Elite's 1 GB production host the instance-principal
  login needs the OCI CLI (delphside/tile-lite-elite#554 installs it). Hosts
  keep two image sets; the registry every release and the candidates `prune`
  leaves. A release copy moves each blob that releases lacks, usually only the
  layers changed since the last release, through the copier's machine
  ([operations](#operations)): Tile Lite Elite's laptop, Dark Portal's
  non-production VM. The builder's removals need the OCI CLI on its machine.
- **Failure.** Gates refuse before a host changes ([§9](#9-gates-and-checks));
  a failed deploy restores ([§11](#11-on-the-host)); after a command's
  [pivot](#errors-results-and-the-pivot) a failed step leaves the rest standing,
  exit 3; a release resumes
  ([§10](#10-the-release-and-its-record)); a failure to move the production
  tag is a warning that gives the commands to move it by hand
  ([§9](#the-production-tag)), and so is one to record a release as
  withdrawn ([§9](#valid-releases)); a registry call is validated,
  translated and retried as [validation and errors](#validation-and-errors)
  says.
- **Limits and timeouts.** `pull_timeout` per environment, set from a pull
  measured on its host (Tile Lite Elite's by delphside/tile-lite-elite#555's
  first deploy); a hook's limit is the application's, such as Tile Lite Elite's
  60-second smoke test. A registry call that may be retried
  ([validation and errors](#validation-and-errors)), and a call over `ssh` that
  is retried ([interruption](#interruption)), get three attempts, waiting 2
  seconds, then 4. A registry call times out after 300 seconds, Tile Lite
  Elite's unmeasured `pull_timeout`. Over `ssh`, `turpin-host status --json`, a
  login and `allowlist` time out after 60 seconds, and `host-install`'s install
  after 300, both guesses; `turpin-host deploy` and `rollback` are bounded by
  `pull_timeout`, the hooks' limits and `--wait`'s, `turpin build` by the
  `build` hook's limit and its registry calls' timeout, and `promote` and
  `remove` by their registry calls' timeout. An `oci-*` login is renewed by
  age, as [logins](#logins) says. The production tag's push is a git call,
  which, like the move's other git calls, times out after 120 seconds
  (`settings.py`'s `GIT_CALL_TIMEOUT`), a guess. The attempts, the waits and
  the four timeouts are starting values, product settings in `settings.py`
  ([§5](#scripts-and-their-dependencies)), set from the first runs' call
  times ([§14](#14-moving-tile-lite-elite-to-it)) and then revisited from the
  run log.
- **Secrets and access.** The tool holds no credential of its own: each
  component's registry login is in its own auth file or the machine user's
  `docker` login, written by those tools, or an API key in `~/.oci/`
  ([§3](#3-oci-registry-integration)), and GitHub's is the `gh` login
  ([§4](#4-github-integration)); the [privileges](#privileges) are
  least access, and a token reaches `turpin login` at a hidden prompt, then
  standard input only. Nothing secret
  reaches a profile, record, tag or log. The production tag's push adds no
  credential, and nor does a `withdrawn/` tag's: they use the git credential
  of [§4's *Credentials used*](#credentials-used).
  Reading production's host state or `/health` (the release's gates, where
  production has no `turpin` state; rehearsal's level, a production deploy's
  *valid release* gate and a rollback read host state only) is a scripted,
  bounded, read-only check each application's CLAUDE.md names.

## 14. Moving Tile Lite Elite to it

The steps below are an application's move to Turpin, from deploying by its own
scripts. Tile Lite Elite is the first to take them; its move, its profile and
hooks, its migration order, its fallback and what changes in it are in
[its design](https://github.com/delphside/programme/blob/main/applications/tile-lite-elite/3.1.7-changes/workstreams/delivery-tooling/545-build-once/design.md),
which this document does not restate.

- **The Python client.** Before the application's work package starts, the
  Python `turpin`, with its `OCIR` adapter
  ([§5](#scripts-and-their-dependencies)), reaches the programme's `main` and
  the application's `programme/` pin moves to it, so that work package is built
  and tested against it.
- **The builder's API key.** Before the first `prune`: make an API key for the
  Oracle user the builder logs in as, with its private key and `config` in
  `~/.oci/` on the builder's machine; install the OCI CLI there; set
  `TURPIN_OCI_COMPARTMENT` in `~/.config/turpin/APP.env`
  ([the registry address](#the-registry-address)).
- **The builder's Buildx builder.** Before the first `turpin build`, check that
  `docker buildx ls` lists a builder named `turpin` with the
  `docker-container` driver ([§5](#the-components)). If it is absent, make it,
  without `--use`, so the default builder, and any script that runs
  `docker compose build`, are untouched:

  ```sh
  docker buildx create --name turpin --driver docker-container
  ```

- **The proof by hand.** Before `prune`, the owner removes one candidate by
  hand on the builder's machine, with the builder's
  [removal credential](#logins), under the policy conditioned on
  `target.repo.name` ([policy](#policy)): an
  `oci artifacts container image list` finding its OCID, then
  `oci artifacts container image delete`. It shows both the lookup and the
  delete work under that policy. The candidate is a multi-arch build, with an
  index, so the proof also shows what the image list holds for one: if it
  lists the platform and attestation manifests as images of their own,
  `remove` deletes each one the index names, after the index, and the design
  says so before the code relies on it.
- **The call times.** Claude reads each registry API and Artifacts API call's
  duration from the run logs of the first `turpin build`, release and `prune`,
  and each `turpin-host status --json` call's from those of the first release,
  `prune` and rehearsal deploy, with the owner's timing of the proof by hand,
  and sets the timeouts and the retry numbers in `settings.py` from them
  ([§13](#13-non-functional-design)).
- **The logins.** Before the first `turpin` command: run `turpin login
  controller`, `copier` and `builder` on the machine that holds each (each asks
  for its Oracle user and auth token; a preview on the builder's machine
  shares the builder's `docker` login); and `docker logout` of any login the
  old release script left in that machine's `~/.docker`, so the builder's and
  the preview's `docker` login is the builder user's alone.
- **The first rehearsal cycle** has no production record to start from. It
  starts from production's commit deployed by the application's own script, and
  the first `turpin deploy` to rehearsal takes
  `--off-level "first turpin deploy"`.
- **The board** reads the release prefix as releases and keeps earlier prefixes
  as history (`history_prefixes`); "running in production" comes from settle
  and `/health` alone.
- **An adopted host** (one that runs the application under another tool before
  Turpin's first deploy) needs of Turpin this much: a first deploy's restore
  leaves what was there, puts back what the deploy overwrote and starts again
  what it stopped ([§11](#11-on-the-host), *A restore*); `turpin release` reads
  production's version from `/health` where production has no Turpin state,
  and the tag of that version at the commit `/health` reports
  ([§9](#which-release-production-runs)); and `turpin host-install` makes the
  application's state folder, each environment's and its `.env`
  ([§11](#11-on-the-host)). The way back from a failure at or after
  `compose up` (a `service` workload's) is the application's own written
  procedure.

The Python client, its `OCIR` adapter and the machines' tools ([§5](#scripts-and-their-dependencies),
[§3](#3-oci-registry-integration)) reach the programme's `main` before an application's `programme/`
pin moves to them, so the application's work is built and tested against them.
