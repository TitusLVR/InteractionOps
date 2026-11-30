from utils.boolean_links_core import (
    boolean_operands, boolean_users, mirror_objects, local_view_of,
    boolean_operand_snapshot, split_cutters, collection_is_removable,
    cutter_report,
)


class Obj:
    def __init__(self, name, modifiers=(), library=None,
                 override_library=None):
        self.name = name
        self.modifiers = list(modifiers)
        self.library = library
        self.override_library = override_library

    def __repr__(self):
        return f"Obj({self.name})"


class Coll:
    def __init__(self, *objs, children=(), library=None):
        self.all_objects = list(objs)
        self.objects = list(objs)
        self.children = list(children)
        self.library = library
        self.override_library = None


class Mod:
    def __init__(self, type, object=None, operand_type="OBJECT",
                 collection=None, mirror_object=None):
        self.type = type
        self.object = object
        self.operand_type = operand_type
        self.collection = collection
        self.mirror_object = mirror_object


class Space:
    def __init__(self, type="VIEW_3D", local_view=None):
        self.type = type
        self.local_view = local_view


# --- boolean_operands -------------------------------------------------

def test_operands_object_mode():
    cutter = Obj("cutter")
    host = Obj("host", [Mod("BOOLEAN", object=cutter)])
    assert boolean_operands([host]) == [cutter]


def test_operands_collection_mode_expands_members():
    a, b = Obj("a"), Obj("b")
    host = Obj("host", [Mod("BOOLEAN", operand_type="COLLECTION",
                            collection=Coll(a, b))])
    assert boolean_operands([host]) == [a, b]


def test_operands_skip_empty_and_non_boolean():
    host = Obj("host", [Mod("BOOLEAN", object=None),
                        Mod("BOOLEAN", operand_type="COLLECTION",
                            collection=None),
                        Mod("MIRROR", mirror_object=Obj("m"))])
    assert boolean_operands([host]) == []


def test_operands_dedup_and_order_across_sources():
    c1, c2 = Obj("c1"), Obj("c2")
    h1 = Obj("h1", [Mod("BOOLEAN", object=c1), Mod("BOOLEAN", object=c2)])
    h2 = Obj("h2", [Mod("BOOLEAN", object=c1)])
    assert boolean_operands([h1, h2]) == [c1, c2]


def test_operands_exclude_sources_themselves():
    c = Obj("c")
    h = Obj("h", [Mod("BOOLEAN", object=c)])
    # c cuts h and h cuts c: neither source is returned as its own result
    c.modifiers.append(Mod("BOOLEAN", object=h))
    assert boolean_operands([h, c]) == []


# --- boolean_users ----------------------------------------------------

def test_users_by_object_operand():
    cutter = Obj("cutter")
    host = Obj("host", [Mod("BOOLEAN", object=cutter)])
    other = Obj("other", [Mod("BOOLEAN", object=Obj("x"))])
    assert boolean_users([host, other, cutter], [cutter]) == [host]


def test_users_by_collection_operand():
    cutter = Obj("cutter")
    host = Obj("host", [Mod("BOOLEAN", operand_type="COLLECTION",
                            collection=Coll(Obj("a"), cutter))])
    assert boolean_users([host, cutter], [cutter]) == [host]


def test_users_multiple_targets_dedup_and_exclude_targets():
    c1, c2 = Obj("c1"), Obj("c2")
    host = Obj("host", [Mod("BOOLEAN", object=c1), Mod("BOOLEAN", object=c2)])
    # c2 also cuts c1 — c2 is a target, so it must not be returned
    c2.modifiers.append(Mod("BOOLEAN", object=c1))
    assert boolean_users([host, c1, c2], [c1, c2]) == [host]


def test_users_ignores_non_mesh_like_objects_without_modifiers():
    class Bare:
        name = "bare"
    cutter = Obj("cutter")
    assert boolean_users([Bare(), cutter], [cutter]) == []


# --- mirror_objects ---------------------------------------------------

def test_mirror_objects_collects_dedup_skips_none():
    e = Obj("empty")
    h1 = Obj("h1", [Mod("MIRROR", mirror_object=e), Mod("MIRROR")])
    h2 = Obj("h2", [Mod("MIRROR", mirror_object=e),
                    Mod("BOOLEAN", object=Obj("c"))])
    assert mirror_objects([h1, h2]) == [e]


# --- local_view_of ----------------------------------------------------

def test_local_view_of_returns_space_only_in_local_view():
    assert local_view_of(None) is None
    assert local_view_of(Space("VIEW_3D", local_view=None)) is None
    assert local_view_of(Space("OUTLINER", local_view=object())) is None
    lv = Space("VIEW_3D", local_view=object())
    assert local_view_of(lv) is lv


# --- boolean_operand_snapshot -----------------------------------------

def test_snapshot_object_and_collection_and_non_boolean():
    c = Obj("c")
    assert boolean_operand_snapshot(Mod("BOOLEAN", object=c)) == ((c,), None)
    a = Obj("a")
    coll = Coll(a)
    assert boolean_operand_snapshot(
        Mod("BOOLEAN", operand_type="COLLECTION", collection=coll)) == ((a,), coll)
    assert boolean_operand_snapshot(Mod("MIRROR", mirror_object=c)) == ((), None)


# --- split_cutters ----------------------------------------------------

def _fields(md):
    return {"BOOLEAN": ("object",), "MIRROR": ("mirror_object",)}.get(md.type, ())


def test_split_unreferenced_cutter_is_removable():
    cutter = Obj("cutter")
    host = Obj("host")  # its Boolean was applied, nothing left
    assert split_cutters([cutter], [host, cutter], _fields) == ([cutter], [])


def test_split_cutter_still_used_by_other_host_is_kept():
    cutter = Obj("cutter")
    other = Obj("other", [Mod("BOOLEAN", object=cutter)])
    assert split_cutters([cutter], [other, cutter], _fields) == ([], [cutter])


def test_split_cutter_used_by_any_object_field_is_kept():
    cutter = Obj("cutter")
    other = Obj("other", [Mod("MIRROR", mirror_object=cutter)])
    assert split_cutters([cutter], [other, cutter], _fields) == ([], [cutter])


def test_split_cutter_in_remaining_operand_collection_is_kept():
    cutter = Obj("cutter")
    other = Obj("other", [Mod("BOOLEAN", operand_type="COLLECTION",
                              collection=Coll(cutter))])
    assert split_cutters([cutter], [other, cutter], _fields) == ([], [cutter])


def test_split_linked_and_override_cutters_are_kept():
    lib = Obj("lib", library=object())
    ovr = Obj("ovr", override_library=object())
    assert split_cutters([lib, ovr], [lib, ovr], _fields) == ([], [lib, ovr])


def test_split_reference_from_removable_cutter_does_not_keep():
    # c1 cuts c2; both are cutters of applied Booleans -> both go
    c2 = Obj("c2")
    c1 = Obj("c1", [Mod("BOOLEAN", object=c2)])
    assert split_cutters([c1, c2], [c1, c2], _fields) == ([c1, c2], [])


def test_split_reference_from_kept_cutter_keeps_chain():
    # host2 still uses c1, and c1 still uses c2 -> both kept
    c2 = Obj("c2")
    c1 = Obj("c1", [Mod("BOOLEAN", object=c2)])
    host2 = Obj("host2", [Mod("BOOLEAN", object=c1)])
    assert split_cutters([c1, c2], [host2, c1, c2], _fields) == ([], [c1, c2])


def test_split_selected_host_that_is_also_cutter_is_removed():
    # a was a host (its Booleans applied) and the cutter of b's Boolean,
    # which was applied too: nothing references it any more
    a = Obj("a")
    b = Obj("b")
    assert split_cutters([a], [a, b], _fields) == ([a], [])


def test_split_dedups_candidates():
    c = Obj("c")
    assert split_cutters([c, c], [c], _fields) == ([c], [])


# --- collection_is_removable / cutter_report --------------------------

def test_collection_is_removable():
    assert collection_is_removable(Coll())
    assert not collection_is_removable(Coll(Obj("a")))
    assert not collection_is_removable(Coll(children=[Coll()]))
    assert not collection_is_removable(Coll(library=object()))


def test_cutter_report():
    assert cutter_report(0, 0) == ""
    assert cutter_report(2, 0) == ", deleted 2 cutter(s)"
    assert cutter_report(1, 3) == ", deleted 1 cutter(s), 3 kept (still in use)"
    assert cutter_report(0, 1) == ", 1 kept (still in use)"
