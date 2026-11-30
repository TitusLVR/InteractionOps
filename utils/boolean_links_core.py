"""Pure helpers for the boolean / mirror link selectors and for deleting
Boolean cutters after an apply — no bpy imports.

Objects are duck-typed: anything with a `.modifiers` sequence whose items
carry `.type` plus the Boolean (`object`, `operand_type`, `collection`)
or Mirror (`mirror_object`) pointer fields. Results are lists in first-
seen order with duplicates removed, and never contain a source object.
"""


def _unique(seq):
    seen = set()
    out = []
    for item in seq:
        key = id(item)
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _boolean_operand_objects(md):
    """Objects a single Boolean modifier reads from (object or every
    member of its operand collection)."""
    if md.type != "BOOLEAN":
        return ()
    if getattr(md, "operand_type", "OBJECT") == "COLLECTION":
        coll = getattr(md, "collection", None)
        return tuple(coll.all_objects) if coll is not None else ()
    obj = getattr(md, "object", None)
    return (obj,) if obj is not None else ()


def boolean_operands(sources):
    """Every object the Boolean modifiers on `sources` cut with."""
    sources = list(sources)
    source_ids = {id(s) for s in sources}
    found = []
    for src in sources:
        for md in getattr(src, "modifiers", ()):
            found.extend(o for o in _boolean_operand_objects(md)
                         if id(o) not in source_ids)
    return _unique(found)


def boolean_users(objects, targets):
    """Objects among `objects` whose Boolean modifiers use any of
    `targets` as an operand (directly or via an operand collection)."""
    target_ids = {id(t) for t in targets}
    users = []
    for obj in objects:
        if id(obj) in target_ids:
            continue
        for md in getattr(obj, "modifiers", ()):
            if any(id(o) in target_ids for o in _boolean_operand_objects(md)):
                users.append(obj)
                break
    return users


def boolean_operand_snapshot(md):
    """(operand objects, operand collection or None) of a Boolean
    modifier, captured before it is applied. Non-Booleans give ((), None)."""
    if md.type != "BOOLEAN":
        return (), None
    coll = None
    if getattr(md, "operand_type", "OBJECT") == "COLLECTION":
        coll = getattr(md, "collection", None)
    return _boolean_operand_objects(md), coll


def is_linked_id(idb):
    """True for library-linked or library-override data blocks."""
    return (getattr(idb, "library", None) is not None
            or getattr(idb, "override_library", None) is not None)


def _referenced_ids(objects, skip_ids, object_fields):
    """ids of objects referenced by the modifiers of `objects` (those in
    skip_ids excluded as referrers): any object pointer field, or
    membership in a Boolean operand collection."""
    refs = set()
    for obj in objects:
        if id(obj) in skip_ids:
            continue
        for md in getattr(obj, "modifiers", ()):
            for name in object_fields(md):
                target = getattr(md, name, None)
                if target is not None:
                    refs.add(id(target))
            refs.update(id(o) for o in _boolean_operand_objects(md))
    return refs


def split_cutters(candidates, objects, object_fields):
    """Split cutter candidates into (removable, kept), first-seen order.

    candidates: cutter objects of Booleans that were just applied.
    objects: every object in the file (their remaining modifiers count).
    object_fields: callable(md) -> names of md's object pointer props.

    A candidate is kept when it is linked / overridden data, or still
    referenced by a remaining modifier of an object that is itself kept
    (a removable cutter's own modifiers keep nothing alive).
    """
    candidates = _unique(candidates)
    removable = [c for c in candidates if not is_linked_id(c)]
    while True:
        refs = _referenced_ids(objects, {id(c) for c in removable},
                               object_fields)
        still = [c for c in removable if id(c) not in refs]
        if len(still) == len(removable):
            break
        removable = still
    removable_ids = {id(c) for c in removable}
    kept = [c for c in candidates if id(c) not in removable_ids]
    return removable, kept


def collection_is_removable(coll):
    """An operand collection can go once it holds no objects and no child
    collections and is local data."""
    return (not is_linked_id(coll) and len(coll.objects) == 0
            and len(coll.children) == 0)


def cutter_report(deleted, kept):
    """Suffix for the INFO report of an apply that deletes cutters."""
    msg = ""
    if deleted:
        msg += f", deleted {deleted} cutter(s)"
    if kept:
        msg += f", {kept} kept (still in use)"
    return msg


def mirror_objects(sources):
    """Every mirror object referenced by Mirror modifiers on `sources`."""
    sources = list(sources)
    source_ids = {id(s) for s in sources}
    found = []
    for src in sources:
        for md in getattr(src, "modifiers", ()):
            if md.type != "MIRROR":
                continue
            mo = getattr(md, "mirror_object", None)
            if mo is not None and id(mo) not in source_ids:
                found.append(mo)
    return _unique(found)


def local_view_of(space):
    """`space` if it is a 3D View currently in local view, else None."""
    if space is None or getattr(space, "type", None) != "VIEW_3D":
        return None
    return space if getattr(space, "local_view", None) is not None else None
