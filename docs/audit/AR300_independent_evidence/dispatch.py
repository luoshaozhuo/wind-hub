import sqlite3

db = sqlite3.connect("file:/capture/events.db?mode=ro", uri=True)
for row in db.execute(
    "select command_id,seq,event_kind,state,at_ms,dispatched_ms,io_settled,published_ms,receive_seq from command_events order by receive_seq,seq"
):
    print(*row, sep="\t")
