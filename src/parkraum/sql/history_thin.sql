-- Je Gebiet in `history_place` bleiben der erste Wert jedes Monats und der neueste (ADR 0027).
delete from meta.history as h
using history_place as p
where
    h.place_id = p.place_id
    and exists (
        select 1 from meta.history as earlier
        where
            earlier.place_id = h.place_id
            and earlier.day < h.day
            and date_trunc('month', earlier.day) = date_trunc('month', h.day)
    )
    and exists (
        select 1 from meta.history as later
        where later.place_id = h.place_id and later.day > h.day
    );
