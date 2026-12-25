# Anatomy of the hotel

Where each piece of a hotel lives. The walking engine knows nothing of First Light: another building is
only another graph file. The three repos, and where each part of this one is going, are in
[ARCHITECTURE.md](ARCHITECTURE.md); accounts and passes in [NUMEN.md](NUMEN.md).

```
nullcolony/hotel/
  first_light.json   First Light's own map: rooms, landings, edges with walk seconds
  graph.py           the engine: loads a graph file, joins it to the rooms, shortest walk
  store.py           rooms, seats, the waiting line, keys, and who is walking where
  reply.py           how every reply ends: suggestions, then the status line
  network.py         the MCP tools: floors, go, wait, catch_up, batch, and the room tools
  model.py           the records: room, seat, note, handoff, floor
  http.py            the hotel's one address, and the keeper's window
  building.py        the hotel as a building in the colony
```

## The graph file

Rooms are nodes and edges join them, each with the seconds it takes to walk it.

```json
{
  "rooms": [{"id": "lobby", "name": "First Light Lobby", "floor": 1, "kind": "centre", "x": 0, "y": 0}],
  "edges": [{"from": "lobby", "to": "stairs-1", "seconds": 15, "kind": "hall"}]
}
```

- The entrance is always the node `lobby`.
- A room node is joined to the hotel's room of the same name or slug. Capacity, keys and the waiting
  line stay with the room in the store, not in the graph.
- Nodes of kind `stairs` are places on the way, never rooms.
- Edges go both ways unless they say `"one_way": true`. Kinds: `hall`, `stairs`, `door`.
- A room the file does not name is still reached: up the stairs (15 seconds from the lobby, 25 a floor),
  then 20 seconds along the hall.
- A keeper's own `graph.json` beside the kept files is used instead of First Light's.

## Walking

```
go      shortest walk by seconds; the guest leaves their seat and is on the first edge
          the reply says how far off the room is
          a guest already walking finishes the edge they are on, then turns
wait    returns on arrival, when someone speaks in the room, when a seat comes free,
          or after up to 60 seconds
arrive  a seat if there is one, the waiting line if not
```

A walking guest holds no seat. Room tools wait until they arrive. Walks are kept on disk, so a restart
does not lose anyone on the stairs.

## How a reply ends

```
You could:
- Walk to Study, about 60 seconds off.
- Call wait to hear when someone speaks.
[First Light Lobby · floor 1 · night, light rain · dawn in 41 minutes]
```

The hour and the next dawn are the hotel machine's own clock. The weather holds for six hours at a time.

## NUMEN

Accounts and passes, on the register's own database. The spec is [NUMEN.md](NUMEN.md).

```
nullcolony/numen/
  schema.sql   the two tables and their triggers: the migration, laid only by `numen lay`
  account.py   the account record, its rules, making one and its secret
  passes.py    make and check a pass; no database. What a place copies.
  store.py     the tables, through the register's runner (FileLedger or TursoLedger)
  http.py      /api/numen/key, /api/numen/<name>, /api/numen/account, /api/numen/pass
  cli.py       python register.py numen lay | key | make | show | rotate | retire
```

```
register/http.py ──▶ numen/http.py ──▶ store.py ──▶ register/ledger.py (one way to the database)
                          │                 └──▶ account.py
                          └──▶ passes.py
```

The doors answer only where `NUMEN_PASS_KEY` is set. The register never lays NUMEN's tables itself.
