-- Vergleicht die Hinweise mit der letzten Aufnahme und hält neue und erledigte fest (ADR 0041).
lock table meta.issue_open in share row exclusive mode;

-- Wartende und gescheiterte Kacheln zeigen noch ein altes oder gar kein Ergebnis.
create table unsettled as
select
    x,
    y
from meta.cell
where queued_at is not null or error is not null;

create table present as
select
    r.region,
    t.osm_type,
    t.osm_id,
    coalesce(t.side, '') as side,
    t.code,
    min(t.cell_x) as cell_x,
    min(t.cell_y) as cell_y
from core.tag_issue as t
inner join meta.region_part as p on st_intersects(p.geom, st_transform(t.geom, 3857))
cross join lateral (values (p.region), ('Alle')) as r (region)
group by r.region, t.osm_type, t.osm_id, coalesce(t.side, ''), t.code;

-- Regeln und Regionen dieser Aufnahme. Ändern sie sich, sagt der Unterschied nichts über OSM.
create table basis as
select
    md5(
        concat_ws(
            ' ',
            (
                select string_agg(s.key || '=' || s.value, ' ' order by s.key)
                from meta.setting as s
                where s.key in ('core', 'rules', 'style')
            ),
            (
                select string_agg(r.name || '@' || r.created_at, ' ' order by r.name)
                from meta.region as r
            )
        )
    ) as value;

create table difference as
select
    p.region,
    p.osm_type,
    p.osm_id,
    p.side,
    p.code,
    p.cell_x,
    p.cell_y,
    'new' as change
from present as p
where
    not exists (
        select 1 from unsettled as u
        where u.x = p.cell_x and u.y = p.cell_y
    )
    and not exists (
        select 1 from meta.issue_open as o
        where
            o.region = p.region
            and o.osm_type = p.osm_type
            and o.osm_id = p.osm_id
            and o.side = p.side
            and o.code = p.code
    )
union all
select
    o.region,
    o.osm_type,
    o.osm_id,
    o.side,
    o.code,
    o.cell_x,
    o.cell_y,
    'closed' as change
from meta.issue_open as o
where
    not exists (
        select 1 from unsettled as u
        where u.x = o.cell_x and u.y = o.cell_y
    )
    and not exists (
        select 1 from present as p
        where
            o.region = p.region
            and o.osm_type = p.osm_type
            and o.osm_id = p.osm_id
            and o.side = p.side
            and o.code = p.code
    );

insert into meta.issue_change (recorded_at, region, code, change, cause, amount)
select
    statement_timestamp() as recorded_at,
    d.region,
    d.code,
    d.change,
    case when b.value is null then 'rules' else 'osm' end as cause,
    count(*) as amount
from difference as d
left join meta.issue_cell as c on d.cell_x = c.x and d.cell_y = c.y
left join basis as b on c.basis = b.value
group by d.region, d.code, d.change, cause;

delete from meta.issue_open as o using difference as d
where
    d.change = 'closed'
    and o.region = d.region
    and o.osm_type = d.osm_type
    and o.osm_id = d.osm_id
    and o.side = d.side
    and o.code = d.code;

insert into meta.issue_open (region, osm_type, osm_id, side, code, cell_x, cell_y)
select
    region,
    osm_type,
    osm_id,
    side,
    code,
    cell_x,
    cell_y
from difference
where change = 'new';

-- Ein Objekt kann in eine andere Kachel rücken, ohne dass sich der Hinweis ändert.
update meta.issue_open as o
set cell_x = p.cell_x, cell_y = p.cell_y
from present as p
where
    o.region = p.region
    and o.osm_type = p.osm_type
    and o.osm_id = p.osm_id
    and o.side = p.side
    and o.code = p.code
    and (o.cell_x != p.cell_x or o.cell_y != p.cell_y);

-- Wartende und gescheiterte Kacheln behalten ihren alten Vermerk. Was sich dort später nach neuen
-- Regeln ändert, zählt deshalb nicht als Änderung in OSM.
delete from meta.issue_cell as i
where
    not exists (
        select 1 from meta.cell as c
        where c.x = i.x and c.y = i.y
    );

insert into meta.issue_cell (x, y, basis)
select
    c.x,
    c.y,
    b.value as basis
from meta.cell as c
cross join basis as b
where c.queued_at is null and c.error is null
on conflict (x, y) do update set basis = excluded.basis;
