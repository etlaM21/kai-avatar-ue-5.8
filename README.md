# Kai Avatar Setup – MASTER_KAI_AVATAR

How Kai's motion tracking (K.ai) drives any MetaHuman in Unreal Engine 5.8, and how the
clone (balaclava print) is controlled. Project: `KaiTracking.uproject`
(`modules/kai-avatar-ue-5.8`).

---

## 1. Overview

```
conductor.py (MediaPipe)  ──OSC /kai/pose/Kai_LiveTracking──┐
Kimodo player             ──OSC /kai/pose/Kai_ProceduralGen─┤  port 9001, localhost only
                                                            ▼
                       MediaPipeLiveLink plugin (C++ Live Link source)
                                                            ▼
MASTER_KAI_AVATAR
 ├─ MannySource (hidden)  ← ABP_Kai_Manny  (Live Link Pose + PoseBlend)
 └─ pushes settings every tick
                                                            ▼
Target MetaHuman (any MetaHuman BP in the level)
 └─ Body  ← ABP_Kai_Body  (Retarget Pose From Mesh ← Manny, CR_Distortion)
```

**Principle:** the master owns all settings and *pushes* them into the AnimBPs.
The AnimBPs never cast to a specific character class, so any MetaHuman works
without changes to its Blueprint.

**Usage:** drag `MASTER_KAI_AVATAR` and a MetaHuman into the level, set
*Target MetaHuman* in the master's Details panel. Done.

---

## 2. Assets (`/Game/_kai`)

| Asset | Skeleton | Purpose |
|---|---|---|
| `MASTER_KAI_AVATAR` | – | Actor Blueprint, the only thing you place |
| `ABP_Kai_Manny` | `SK_Mannequin` | Live Link → Manny, blends live tracking and generated motion |
| `ABP_Kai_Body` | `metahuman_base_skel` | Retargets Manny onto the MetaHuman body, applies distortion |

The old assets (`SKM_Manny_Simple_LiveLink`, `MH_LiveLink_Retarget-Manny`) still contain
casts to `BP_NewMetaHumanCharacter` and only work with that character. Don't use them
for new setups.

---

## 3. Live Link source (MediaPipeLiveLink plugin)

- The plugin **creates its source automatically at engine start**
  (`AddDefaultSource` in `MediaPipeLiveLink.cpp`): OSC receiver on port **9001**,
  bound to all interfaces, but only packets from localhost are accepted.
- Subjects: `Kai_LiveTracking` (webcam, `conductor.py`) and `Kai_ProceduralGen`
  (Kimodo player). They are registered immediately (shown yellow until data arrives).
  Any other `/kai/pose/<Name>` creates its own subject on the first packet.
- Message: 1 "present" float + 7 floats per bone (position xyz, rotation quat xyzw),
  60 bones (22 body + 2 × 19 finger bones), in Manny's bone order.
- **Do not use a Live Link Preset.** The automatic source is created without a
  factory, so a preset saved from it fails ("The factory is not defined"), and
  `Apply to Client` removes the working source first. Fix only needed if presets
  are wanted later: set `Settings->Factory` and `ConnectionString` in `AddDefaultSource`.

---

## 4. ABP_Kai_Manny

- Skeleton: `SK_Mannequin`, used on `SKM_Manny_Simple`.
- AnimGraph: two `Live Link Pose` nodes (`Kai_LiveTracking`, `Kai_ProceduralGen`)
  → `Two Way Blend` (Alpha = `PoseBlend`) → Output.
- Variable: `PoseBlend` (Float 0–1). Set by the master. 0 = live tracking (mirror),
  1 = generated motion.
- No Event Graph logic (no owner cast).

## 5. ABP_Kai_Body

- Skeleton: `metahuman_base_skel` (shared by all MetaHuman bodies, so retargeter and
  AnimBP work for every MetaHuman).
- AnimGraph: `Retarget Pose From Mesh` (IK retargeter Manny → MetaHuman)
  → `Control Rig (CR_Distortion)` → Output.
- Variables: `DistortGain`, `DistortHeadFix` (set by the master). If the
  `Blend List by Enum` is used, its value must also be a variable with a sensible
  default (it used to come from the old character BP).
- Retarget source, one of two variants:
  - **A:** *Retarget From* = Custom Skeletal Mesh Component, `SourceMesh` variable
    (type: Skeletal Mesh **Component**) set by the master.
  - **B:** *Retarget From* = Parent Skeletal Mesh Component; the master attaches the
    MetaHuman's Body component to `MannySource` at runtime.
  - Variant in use: ______

---

## 6. MASTER_KAI_AVATAR

### Components
- `DefaultSceneRoot`
- `MannySource` (Skeletal Mesh Component)
  - Mesh `SKM_Manny_Simple`, Anim Class `ABP_Kai_Manny`
  - **Visibility Based Anim Tick Option = Always Tick Pose and Refresh Bones**
    (otherwise the hidden Manny stops animating and the MetaHuman freezes)
  - No collision, no shadow; location/rotation as in the old `MannySource`

### Variables
| Variable | Type | Notes |
|---|---|---|
| `TargetMetaHuman` | Actor ref | Instance Editable – the MetaHuman to drive |
| `BodyAnimClass` | Anim Instance class | Default `ABP_Kai_Body` |
| `PoseBlend` | Float | Mirror ↔ generated motion |
| `DistortGain`, `DistortHeadFix` | Float | Distortion control rig |
| `ShowManny` | Bool | Debug: show the Manny proxy |
| `MannyAnim`, `BodyAnim`, `TargetBody` | refs (private) | Cached at BeginPlay |

### Construction Script
- `MannySource → Set Visibility (ShowManny)`

### BeginPlay (order matters)
1. *(optional)* `Delay 0.0` – lets the MetaHuman finish its own BeginPlay first.
2. `Attach Actor To Component` (TargetMetaHuman → DefaultSceneRoot, Snap to Target, Keep World scale).
3. Find the body: `Get Components by Class (Skeletal Mesh Component)` →
   object name `== "Body"` → `TargetBody`.
4. Variant B only: `Attach Component To Component (TargetBody → MannySource, Keep World)`.
   Attach **before** setting the anim class.
5. `TargetBody → Set Anim Instance Class (BodyAnimClass)`.
6. `TargetBody → Get Anim Instance → Cast To ABP_Kai_Body` → `BodyAnim`
   (variant A: set `BodyAnim.SourceMesh = MannySource`).
7. `MannySource → Get Anim Instance → Cast To ABP_Kai_Manny` → `MannyAnim`.
8. `TargetBody → Add Tick Prerequisite Component (MannySource)` – Manny evaluates
   first each frame (no lag / jitter).

### Tick
- `MannyAnim.PoseBlend = PoseBlend`
- `BodyAnim.DistortGain / DistortHeadFix = …`

---

## 7. MetaHuman Blueprints

- **Use Live Link must be off** (in the Blueprint *and* on the placed instance). When
  on, MetaHuman's `LiveLinkSetup` swaps in `ABP_MH_LiveLink` and the retarget never runs.
- No `MannySource` component and no retarget/cast logic needed in the MetaHuman BP.
- `BP_NewMetaHumanCharacter` (KaiTracking level) still uses the old setup until migrated.

---

## 8. Clone (balaclava print)

- Assets in `/Game/_cloning`, level `CloneWorld`, character `BP_MH_CloneCharacter`.
- Balaclava: skeletal mesh copied from the face mesh (same UVs), child of `Face` with
  `Set Leader Pose Component (Face)`. Material `BalaclavaMat_Inst`, texture parameter
  **`Albedo`**.
- `ApplyBalaclavaPrint(Path)`: strip quotes from the path → `Import File as Texture 2D`
  → dynamic material instance → `Set Texture Parameter Value ("Albedo")`.
- `BP_CloneManager` (placed in CloneWorld): OSC server **127.0.0.1:8010**,
  Start Listening on, server stored in a variable (otherwise garbage-collected).
  - `/clone/face <string path>` → `ApplyBalaclavaPrint`
  - `/clone/height <float>`, `/clone/proportions <floats…>` – reserved for body proportions
- Texture generation (Python, `modules/kai-avatar-setup`):
  `python balaclava_texture.py webcam.jpg landmark_uv.json render_faceUV.exr out`
  - Needs `face_landmarker.task` and `selfie_segmenter.tflite` next to the script
    (without the segmenter it falls back to GrabCut).
  - Write the PNG under a temporary name and rename, so UE never reads a half-written file.

---

## 9. Troubleshooting

| Symptom | Check |
|---|---|
| Nothing moves, not even Manny | Live Link window: MediaPipe source present? `conductor.py` running on port 9001? Subject green? |
| Manny moves, MetaHuman doesn't | AnimBP debugger on `ABP_Kai_Body` (Debug Object = the body). Not listed → something resets the anim class (Use Live Link?). Listed → retarget source / enum branch |
| Source disappears on Play | A Live Link Preset is being applied – remove it |
| MetaHuman lags a frame / jitters | Tick prerequisite (BeginPlay step 8) |
| Cast To ABP_Kai_Manny fails | `MannySource` Anim Class must be `ABP_Kai_Manny` |
| Balaclava texture doesn't change | Path in quotes? DMI applied to the component (component version of Create Dynamic Material Instance)? Parameter name `Albedo`? |
| OSC messages stop after a while | OSC server not stored in a variable |