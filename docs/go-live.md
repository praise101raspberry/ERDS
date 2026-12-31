# Going live

Work through this from top to bottom. **Do not add a real client until every box is ticked.**

## 1. Before you pay for anything

- [ ] A security company has agreed to a pilot.
- [ ] It agreed in writing to **keep its current system and phones running** during the pilot.
- [ ] A lawyer has checked the agreement, the privacy notice and what POPIA asks of you.
- [ ] Your Information Officer is registered with the Information Regulator.
- [ ] The rare crash when the console starts has been solved, or the operators know to start it again.
- [ ] Map and address lookups: the free [OpenStreetMap maps](https://operations.osmfoundation.org/policies/tiles/) and [Nominatim lookups](https://operations.osmfoundation.org/policies/nominatim/) are for light use only, at most one lookup a second in total. Read both policies, and choose a paid provider before growing beyond a small pilot.

Each security company needs **its own server**. Siyeza cannot yet keep the data of several companies apart.

## 2. Buy

- [ ] A **domain name**.
- [ ] A **server** in South Africa: Ubuntu 24.04, 4 GB of memory, 40 GB of disk, with its own IP address.
- [ ] **Storage for backups at a different company** than the server.

Use strong, different passwords and two-step login for all three accounts. Whoever gets into them gets everything.

## 3. Set up the server

1. On your own computer, make a key if you have none: `ssh-keygen -t ed25519`
2. Add the public key (`~/.ssh/id_ed25519.pub`) to the server. Most companies ask for it when you order. Otherwise: `ssh-copy-id root@<server IP address>`
3. At the domain company, add an **A record** that points your domain to the server's IP address. This can take a few hours to work.
4. Log in with `ssh root@<server IP address>`, then:

```
curl -fsSLO https://raw.githubusercontent.com/praise101raspberry/ERDS/main/scripts/server/setup.sh
bash setup.sh <your domain> <control room phone number>
```

The script installs updates, turns on the firewall, allows logins with a key only, creates new secrets, and starts Siyeza with HTTPS and daily backups. It is safe to run again.

- [ ] **Before closing that window**, a second `ssh` login works.
- [ ] `https://<your domain>/health` says `healthy`, without a browser warning.
- [ ] The admin account exists, with a new, strong password: `cd /opt/siyeza && docker compose exec api python -m scripts.create_admin`
- [ ] A copy of `/opt/siyeza/.env` is in your password manager. **Never** send it by email or chat.

## 4. Make the backups safe

A backup is made every day in `/opt/siyeza/backups`, kept for 30 days, and test restored. If the server is lost, those are lost too, so copy them elsewhere:

1. Run `rclone config`. Add your storage, then add a second remote of the type **crypt** on top of it, so the files are encrypted. Keep its passwords in your password manager: without them, the copies are useless.
2. In `/opt/siyeza/.env`, set `OFFSITE_REMOTE=` to the name of the crypt remote, for example `offsite:`
3. Test it: `systemctl start siyeza-offsite && journalctl -u siyeza-offsite -n 5`

- [ ] The files are visible with `rclone ls offsite:`
- [ ] You have **practised a restore** (see below), before there is real data.

## 5. Know when something breaks

- [ ] An uptime monitor checks `https://<your domain>/health` every minute, and **phones or messages you**. It also notices when the database is down.
- [ ] A "heartbeat" monitor expects a call every day. Put its address in `.env` as `BACKUP_PING_URL=`, then run `docker compose up -d`. You are warned when backups stop. Failed copies call the same address with `/fail` added, as Healthchecks.io uses.
- [ ] You have tested both, by stopping the app for a few minutes: `docker compose stop api`, then `docker compose start api`

## 6. Test with real phones

Use made-up people, on at least one Android phone and one iPhone.

- [ ] A client logs in, allows location, and adds the page to the home screen.
- [ ] Holding HELP makes an alert, with the right position on the map.
- [ ] An alert from **away from home** shows where the phone is, not the home address.
- [ ] With **no signal**, the phone says NOT SENT YET, and sends the alert when the signal is back.
- [ ] The call button phones the **control room**.
- [ ] A guard shares their location, and gets a callout with sound.
- [ ] The client sees the vehicle coming, and arriving.
- [ ] A cancelled alert stays open for the operator.
- [ ] Resetting a password logs that phone out.
- [ ] The test people and incidents are gone, or clearly marked, before real clients are added.

## 7. The people

- [ ] Operators have practised with the [how-to guide](how-to-use.md), including what to do when Siyeza is down.
- [ ] Clients know that the app needs internet, does not work from a locked phone, and that they should **phone if nobody answers**.
- [ ] Everybody knows whom to call when it breaks, day or night.

## Looking after it

Run these in `/opt/siyeza`.

| What | How |
|---|---|
| Is it running? | `docker compose ps` |
| What went wrong? | `docker compose logs --tail 100 api` |
| Back up now | `docker compose exec backup sh /scripts/backup.sh once` |
| Install a new version | `sudo scripts/server/update.sh` (makes a backup first) |
| Go back to a backup | `sudo scripts/server/restore.sh backups/<file>` |
| Restart after system updates | `sudo reboot`, once a month, at a quiet time. Siyeza starts again by itself |

Updates and restores stop Siyeza for a few minutes. Warn the control room first.

**Every month:** practise a restore, check that the copies elsewhere are recent, and remove accounts that are no longer used.

**After a restore**, the data from just before it is kept in the database `erds_old` until the next restore, in case something is missing.

### If the server is lost

1. Order a new server, point the domain to it, and follow step 3.
2. Set up `rclone` again with the saved passwords, and copy the backups back: `rclone copy offsite: /opt/siyeza/backups`
3. Restore the newest one: `sudo scripts/server/restore.sh backups/<file>`

Logins from before stop working, because the new server has new secrets. Everybody logs in again with their usual password.
