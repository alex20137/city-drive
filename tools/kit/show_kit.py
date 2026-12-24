"""A street put together in Unreal from a list made by citygen/tests/street, to look at the kit in the engine. KIT_STREET=<list> KIT_EYE="x y z tx ty tz" KIT_OUT=<png> KIT_SUN="bearing height" """
import math, os, unreal
A = unreal.EditorAssetLibrary; ex, ey, ez, tx, ty, tz = map(float, os.environ["KIT_EYE"].split()); OUT = os.environ["KIT_OUT"]; az, el = map(float, os.environ.get("KIT_SUN", "120 40").split()); REACH = float(os.environ.get("KIT_REACH", "220"))
world = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); world.new_level("/Game/Look"); act = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MILAN = float(os.environ.get("KIT_CITY") == "milano"); kit = A.load_asset("/Game/CityStream/Kit/MPC_Kit"); vals = [v.copy() for v in kit.get_editor_property("scalar_parameters")]
for v in vals: v.set_editor_property("default_value", MILAN)
kit.set_editor_property("scalar_parameters", vals)
def spawn(c, p=(0, 0, 0), r=(0, 0, 0)): return act.spawn_actor_from_class(c, unreal.Vector(*p), unreal.Rotator(roll=r[0], pitch=r[1], yaw=r[2]))
V = lambda x, y, z: unreal.Vector((x - ex) * 100, -(y - ey) * 100, z * 100)
groups, roofs = {}, []
for l in open(os.environ["KIT_STREET"]):
    a = l.split()
    if a[0] == "P":
        x, y, z, yaw, su, sz = map(float, a[2:8])
        if math.hypot(x - ex, y - ey) > REACH: continue
        wall = int(a[8], 16); wear, surface, frame, shutter, trim, base, room, lit, seed = map(int, a[9:18])
        groups.setdefault(a[1], []).append((unreal.Transform(V(x, y, z), unreal.Rotator(yaw=-math.degrees(yaw)), unreal.Vector(su, 1, sz)), (wall, wear + 256 * surface + 65536 * (frame + 8 * trim), shutter + 8 * base + 256 * room + 65536 * lit, seed / 255)))
    elif a[0] == "B":
        x, y, z, yaw, L, d, h = map(float, a[1:8])
        if math.hypot(x - ex, y - ey) > REACH * 2: continue
        groups.setdefault("x_raybox_a", []).append((unreal.Transform(V(x, y, z), unreal.Rotator(yaw=-math.degrees(yaw)), unreal.Vector(L, d, h)), (int(a[8], 16), 120 + 256, 0, .5)))
holder = spawn(unreal.Actor); sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem); n = 0; missing = {}
def alike(name):
    if A.does_asset_exist("/Game/CityStream/Kit/" + name): return A.load_asset("/Game/CityStream/Kit/" + name)
    f, v = name.rsplit("_", 1); have = [f + "_" + c for c in "abcdefghij" if A.does_asset_exist("/Game/CityStream/Kit/%s_%s" % (f, c))]; missing[f] = missing.get(f, 0) + 1
    return A.load_asset("/Game/CityStream/Kit/" + have[(ord(v) - 97) % len(have)]) if have else None
root = sub.k2_gather_subobject_data_for_instance(holder)[0]
for name, items in groups.items():
    mesh = alike(name)
    if not mesh: continue
    h, why = sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.InstancedStaticMeshComponent)); c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
    c.set_static_mesh(mesh); c.set_editor_property("num_custom_data_floats", 4); c.set_editor_property("mobility", unreal.ComponentMobility.STATIC); c.add_instances([t for t, _ in items], False, True)
    if name != "x_raybox_a": c.set_editor_property("visible_in_ray_tracing", False)
    for i, (_, v) in enumerate(items):
        for k, q in enumerate(v): c.set_custom_data_value(i, k, q, False)
    n += len(items)
unreal.log("Kit look: %d copies, %d meshes, borrowed %s" % (n, len(groups), missing))
floor = spawn(unreal.StaticMeshActor, (0, 0, -2)); floor.static_mesh_component.set_static_mesh(A.load_asset("/Engine/BasicShapes/Plane")); floor.static_mesh_component.set_material(0, A.load_asset("/Engine/BasicShapes/BasicShapeMaterial")); floor.set_actor_scale3d(unreal.Vector(900, 900, 1))
sun = spawn(unreal.DirectionalLight, (0, 0, 900), (0, -el, az - 90 + 180)); s = sun.get_component_by_class(unreal.DirectionalLightComponent); s.set_editor_property("intensity", 8.0); s.set_editor_property("atmosphere_sun_light", True); s.set_mobility(unreal.ComponentMobility.MOVABLE)
spawn(unreal.SkyAtmosphere); k = spawn(unreal.SkyLight).get_component_by_class(unreal.SkyLightComponent); k.set_mobility(unreal.ComponentMobility.MOVABLE); k.set_editor_property("real_time_capture", True); spawn(unreal.ExponentialHeightFog)
pp = spawn(unreal.PostProcessVolume); pp.set_editor_property("unbound", True); q = pp.get_editor_property("settings"); q.set_editor_property("override_auto_exposure_bias", True); q.set_editor_property("auto_exposure_bias", float(os.environ.get("KIT_BIAS", "0.6"))); pp.set_editor_property("settings", q)
d = unreal.Vector((tx - ex), -(ty - ey), tz - ez); cam = spawn(unreal.CameraActor, (0, 0, ez * 100), (0, math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), math.degrees(math.atan2(d.y, d.x)))); cam.camera_component.set_editor_property("field_of_view", 73.7)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).pilot_level_actor(cam)
state = dict(t=0, task=None)
def tick(dt):
    state["t"] += 1
    if state["t"] == 240: state["task"] = unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, OUT, cam)
    if state["t"] > 260 and (os.path.exists(OUT) or state["t"] > 2500): state["done"] = state.get("done", 0) + 1
    if state.get("done", 0) == 30: unreal.log("Kit look: finished"); unreal.unregister_slate_post_tick_callback(handle); unreal.SystemLibrary.quit_editor()
handle = unreal.register_slate_post_tick_callback(tick)
