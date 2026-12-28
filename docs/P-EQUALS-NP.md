# The P = NP switch

A precaution, off by default, ready to turn on. It protects **who owns each building**, and its
address in the colony, under one assumption: **P = NP, with an algorithm that runs in at most n³.**

```
NULLCOLONY_ASSUME_P_EQ_NP=1
```

Set it on every process (the colony on your machine, and the Vercel project's environment), then
restart. In null-campus, `python colony.py --check` says whether it is on, and how many pads are held.

The register's half is in this repository. What the hotel, office and exchange do is in null-campus.

## What the assumption breaks

If P = NP and the algorithm is that fast, anything that is only protected because a problem is hard
to solve falls, for anyone who records traffic or takes a file:

| Today's protection | Under the assumption |
| --- | --- |
| HTTPS (key exchange, certificates) | Read and rewritten by anyone on the path, including traffic recorded before |
| Stored hashes (claims, badges) | Turned back into a value that matches |
| HMACs and signatures (relay, GitHub webhooks, commits) | Forged by anyone who has seen a few |
| Passphrase encryption (the office vault) | Opened by anyone who takes the file |
| Random generators | Predictable from enough of their other output |

What does not fall needs no hard problem at all:

- **Being at the machine.** A request over loopback, with no proxy between, uses no cryptography.
- **One-time pads.** Random bytes carried by hand between two places, each used once.
- **One-time MACs.** A polynomial MAC over the integers modulo 2¹²⁷ − 1, keyed by 32 bytes of pad used
  once. However fast an attacker computes, a forgery succeeds only by luck, with probability at most
  (L+1)/2¹²⁷ for a message of L blocks.

## What the switch does

Ownership is decided only by **presence at the machine** or by **a one-time pad**. Nothing that
crossed a network is believed for it.

- **The register on your machine** still takes its own machine's word: a building beside it keeps,
  renames or moves its address as before. A building elsewhere must sign any change (a new address,
  a new name, kind or reach) with a one-time MAC from its pad. A check-in that changes nothing needs
  no pad: it only keeps the listing fresh.
- **The register in the cloud freezes.** No pad can reach it without a network, so it changes no
  listing: it keeps leading to every building at the address it has, and refuses new addresses,
  moves and renames. Changes are made at the register on your machine, the fallback.
- **No claim is believed or handed out**, and no relay secret is kept: both crossed a network.
- **Signed visitors are not believed**: the relay signature is an HMAC.
- **The hotel's keeper key** works only from the hotel's own machine.
- **The office admits badges only on its own machine.** A badge sent over a network can be read on
  the way, and so can everything the office answers. Remote agents are shut out while the switch is
  on; agents on the same machine, connecting to `127.0.0.1`, are not.
- **The office takes no GitHub events**: their signatures could be forged.
- **The exchange takes reviewers' badges only on its own machine.** Agents with loose exchange IDs
  still come and go from anywhere: an exchange is open.
- **NUMEN accounts take secrets only on the register's own machine, or by an account pad.** Passes,
  passkeys and app sign-in stay refused. The cloud copy of NUMEN freezes for all changes while reads
  remain open. On the register's own machine, `python register.py numen pad NAME` creates
  `pads/numen/<name>.pad`; carrying a copy by hand lets a remote client sign `/api/numen/self` or
  `/api/numen/secret` with a one-time MAC (`pnp.Pad.sign({"account": "NAME", ...})`).
- **The window says so**, on every page, and on the cloud that its listings are frozen.

## The pad ceremony

For each building that checks in from another machine, at the register on your machine:

```
python register.py pad far-light
```

It makes `pads/register/far-light.pad` (1 MB: 32,768 proven changes; `--mb` for more). The name is
the address the building will hold: its name as an address, or the address it was given before.

**Carry a copy by hand**, on a USB stick, never over a network, to the building's machine, as
`<its data folder>/pads/<the register's host>.pad`, for example `pads/home.nullcolony.net.pad`. Copy
only the `.pad` file. Each side keeps its own mark (`.pad.used`) of what it has spent, which only
moves forward: no key is ever used twice, and a message heard again is refused.

For the highest bar, draw the pad from a hardware random source instead of the operating system's
generator:

```
python register.py pad far-light --from /dev/hwrng
```

A pad is never remade in place: both sides must hold the same bytes. To replace one, delete both
copies and their marks, and make a new one.

## What it cannot protect

The switch is about ownership. Some things no software switch can give back under this assumption:

- **Privacy on the network.** Anyone on the path can read what agents and buildings say over HTTPS,
  and change it. The switch makes sure that no one can take a building or its address that way, not
  that traffic arrives untouched. Hotels and exchanges are open buildings, and stay usable.
- **Files at rest.** The office vault falls if the file is taken. Keep the machine physically safe.
  A vault encrypted with a pad kept on removable media is a later step.
- **Hotel room keys and loose IDs** are not ownership. They stay as they are, and can be read on the
  way.
- **GitHub, and anything else outside**, rests on the same broken assumptions.

## Turning it off

Unset `NULLCOLONY_ASSUME_P_EQ_NP` and restart. Nothing is lost: addresses, claims made before, and
pads all stay. Claims and relay secrets work again from the next check-in.
