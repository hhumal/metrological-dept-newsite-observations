# Deployment

The collector runs on a Debian/Ubuntu VPS every 10 minutes as the `ubuntu` user,
following the same layout as the other archives on this host:

- code: `/home/ubuntu/meteo-observations-archive`
- logs: `/home/ubuntu/meteo-observations-archive-logs`
- env: `/home/ubuntu/.meteo-observations-env`
- deploy key: `/home/ubuntu/.ssh/meteo_observations_deploy`
- systemd units: `meteo-collector.service`, `meteo-collector.timer`

Nothing here runs until you execute it on the server.

## Provision

From your local machine (Git Bash), if you already hold the VPS key:

```bash
KEY_PATH=New_VPS/id_rsa bash scripts/provision-remote.sh
```

This runs the two installer passes, adds the generated deploy key to GitHub with
`gh`, and finishes with the timer and first bootstrap. The steps below are the
manual equivalent.

1. Copy the repository to the VPS and run:

   ```bash
   sudo bash scripts/install.sh
   ```

2. `install.sh` installs `python3`, `git` and `util-linux`, generates an ed25519 key,
   and prints the public key. Add it in GitHub: **Settings → Deploy keys → Add deploy
   key**, tick **Allow write access**. Press Enter to continue; the script retries
   `git ls-remote` until the key works.

3. It clones to `/home/ubuntu/meteo-observations-archive`, writes
   `/home/ubuntu/.meteo-observations-env`, installs and enables
   `meteo-collector.timer`, then runs a bootstrap and a dry run.

The key is preferable to a personal access token: it is scoped to this one repository,
cannot access other repos, and does not expire with an account.

## Schedule

Systemd timer (`OnCalendar=*:0/10`, persistent, 1 s accuracy):

```bash
systemctl list-timers meteo-collector.timer
journalctl -u meteo-collector.service -f
```

Cron fallback: `deploy/crontab.example`.

`scripts/run.sh` takes an exclusive `flock` on `var/run.lock`, and the service
also wraps it in `flock` on `/tmp/meteo-observations.lock`, so overlapping runs exit
without work. The collector itself also locks `var/collector.lock` when invoked directly.
`scripts/bootstrap.sh` is safe to re-run; it only fills gaps.

## Environment (`/home/ubuntu/.meteo-observations-env`)

| Variable | Default | Meaning |
|---|---|---|
| `METEO_REPO_DIR` | `/home/ubuntu/meteo-observations-archive` | repository working copy |
| `METEO_PUSH` | `1` | push commits to GitHub |
| `METEO_COMMIT_MIN` | `60` | minimum minutes between data commits |
| `GIT_SSH_COMMAND` | deploy key | SSH identity used by git |
| `METEO_REQUEST_GAP` | `0.5` | seconds between HTTP requests |

`--no-push`, `--no-git`, `--sources`, `--commit-interval-min` and `--request-gap` are
also available on the CLI.

## Manual checks

```bash
cd /home/ubuntu/meteo-observations-archive
sudo -u ubuntu python3 -m collector run --no-push
sudo -u ubuntu python3 -m collector verify
git status --porcelain
```

## Recovery

- **Torn last line** after a crash: `read_jsonl` ignores it; the next append repairs the
  file. `verify` reports if any record is unparsable.
- **Stuck lock**: delete `var/collector.lock` or `var/run.lock` only if no run is active
  (stale takeover after 30 minutes).
- **Push rejected**: the collector rebases and retries three times, then leaves the
  commit local for the next run. Never force-push data branches.
- **Missed days**: `scripts/bootstrap.sh` backfills the station history the server still
  exposes (~6 days), all report PDFs and all rainfall rasters that are listed.

## Single writer

Run push-enabled collection on one host only. Local testing should use `--no-push` (or a
separate `--data-dir`), otherwise two writers append to the same day files and one
writer's commits will race the other's.
