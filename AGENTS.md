# Project Epoch Agent Rules

## Absolute invariants

- Do not include or commit ROM files, patched ROM files, save files, or extracted copyrighted game data.
- Keep clean ROMs, generated SRMs, emulator states, and raw traces under ignored local-only directories.
- Generated IPS/BPS patches are allowed only when a source builder reproduces them deterministically.
- Every generated artifact must include hashes, reproduction steps, and an evidence level.
- Preserve recovered artifacts unchanged under `recovered/`.
- Preserve all existing game content and its original IDs, including unused,
  cut, debug-only and cheat-accessible equipment, weapons, Techs and resources.
  Absence from ordinary gameplay is not permission to reuse a record, selector,
  asset or byte range. Schala additions require separately named expanded
  storage and explicit mappings that retain the original content and behavior.
  This is Andrei's explicit October 20 preservation requirement; future item
  and Tech work must include the affected legacy/cheat-accessible paths in its
  compatibility checks, without replaying unrelated historical proof chains.
- Every same-size ROM mutation or patch builder must run the fail-closed intent
  and complete-diff audit in `tools/validate_rom_write_intents.py` before
  writing an image or emitting a patch. Safe modes must pass. A preserved
  retired-unsafe reproduction may continue only when the guard returns its
  expected explicit rejection; it must remain opt-in, quarantined, and
  forbidden as a production input. The size-changing inert ExHiROM scaffold is
  the sole structural exception and must pass
  `schala_rom_scaffold.validate_exhirom_scaffold` with exact source/mirror/
  header/fill invariants.
- Canonical ROM bytes are production-default-deny. Production payloads belong
  only in source-controlled named expanded allocations; vanilla instruction
  hooks require exact approved spans and pinned preimages. The trusted
  production hook and allocation catalogs remain empty until evidence is
  explicitly promoted.
- A separate original-cartridge diagnostic contract accepts only the pinned
  eight-MiB literal all-`$FF` source, a private-only schema, and seven fixed
  original diagnostic sections. Its two explicit APIs in the write guard
  perform intent and complete-diff audits before image emission. It changes
  no legacy source kind, production catalog or game ownership. The original
  package test cartridge has two identical guarded builds; this is static
  construction evidence, separate from all native execution claims.

## Namespace doctrine

These are separate namespaces. Never conflate them.

### Logical playable PC ID

- `$00-$06`: vanilla playable PCs.
- `$07`: Project Epoch candidate eighth playable identity; undefined as a complete PC in vanilla.
- `$80`: empty party slot in save-editor tooling.

### Save/editor record index

- Records `$00-$06`: vanilla playable PCs.
- Record `$07`, slot-relative `$0430`: not a valid PC record. Save editors may
  display it as Epoch, but `$0430-$0436` are the seven PC tech-progress bytes
  and `$0437-$043D` are learned-tech masks. The remainder is not fully mapped;
  preserve the whole region.
- Slot-relative `$0480`: not an approved Project Epoch record. It lies inside
  the vanilla save serializer's first `$05B0`-byte region, and the checksum
  covers the whole `$A00` slot. The bounded global SRAM gap
  `$30:7E00-$30:7FDF` is the preferred versioned-sidecar candidate, pending
  save/load/NG+/erase proof; expanded SRAM is the fallback.
- Candidate v1 sidecars never populate live state through the production-facing
  load planner. Even a structurally valid v1 record is
  `legacy-v1-migration-required` safe-empty because its 16-bit checksum cannot
  prove slot provenance. Keep all v1 reserved bytes zero. Offline migration
  requires an explicit full-SRAM/source-slot-bound caller provenance assertion;
  it is never automatic and cannot make a false assertion trustworthy.
- Candidate v2 keeps the exact `$A0` size and gameplay offsets, assigns physical
  slot ID/profile to `$0E/$0F`, and stores a full SHA-256 binding at `$80-$9F`.
  Profile 1 hashes the exact full `$A00` vanilla slot plus the 16-byte
  `PE07BIND` version/profile/slot/length trailer. The legacy checksum remains a
  preflight only. Unknown versions/profiles, invalid CRC or fields, checksum,
  physical-slot, or digest mismatch are safe-empty.
- A relocatable correctness-first 65C816 profile-1 SHA implementation now
  matches all three physical-slot vectors in a standalone current-bsnes
  benchmark while preserving `A/X/Y/P/DBR/D/SP`, scratch guards, invalid-output
  refusal, and the benchmark's minimal NMI counter. It takes 366-367 frames
  (about 6.1 seconds) per digest. A separate fixed-rotate candidate passes the
  same two-run evidence at 123-124 frames (about 2.05 seconds), an
  approximately threefold improvement that still fails synchronous production
  timing. Its baseline and current-source manifests are independent; the
  source-drifted intermediate manifest is rejected. The bounded
  eight-round-unrolled core with exactly `$4000` bytes of generated,
  exhaustively verified sigma tables also passes twice, at 68-69 frames
  (about 1.14 seconds). That exceeds its predeclared 30-frame stop gate, so no
  synchronous or cooperative game integration is allowed. The next step is an
  explicit choice between a deliberately longer profile-`$01` transition and
  a separately numbered/proved integrity-only profile. The benchmark's
  `$7E4000` scratch and `$41/$42` code/data are synthetic diagnostic
  addresses, not approved Project Epoch allocations. The standalone all-`$FF`
  complete-diff builder is not an exception to or approval from the
  canonical-ROM write guard. No game hook, SRAM ownership, real interrupt
  policy, or production SHA placement is approved.
- The source load planner's preclear witness is only a caller assertion bound
  to one full SRAM image and slot; it is not runtime proof that live PC `$07`
  was cleared. Full load restores roster/joined bytes after preclear, so every
  safe-empty result after a valid vanilla copy must also replace exact roster
  ID `$07` with `$87` and clear joined bit `$01` before party consumers. If
  vanilla validation fails, abort before copy and expose no party-write target.
  A valid v2 result may publish only when its quest state agrees with an
  in-namespace, duplicate-free serialized PC `$07` roster/joined state.
- Normal save must invalidate the selected sidecar first, let vanilla finish
  the complete `$A00` slot plus metadata, then bind/write v2 and commit its
  magic last. New Game+ at `$FF:FB3B` may stage retain/reset live state only;
  no new vanilla slot exists there, so v2 rebinding waits for the first later
  normal save. Erase must invalidate exactly one selected `$A0` record.
- The host lifecycle executor proves source ordering only. Invalid vanilla
  aborts before any sidecar read or party target; SafeEmpty after a valid copy
  sanitizes exact `$07` even beside otherwise malformed roster bytes. Erase
  must break sidecar byte `$00` before clearing `$01-$9F`, and native magic
  invalidation comes last. Do not promote these host results to runtime
  evidence.

### Graphics source index

- `$00-$06`: vanilla playable-character sources.
- Low indices beyond `$06` are occupied by existing engine actors or vehicles unless tracing proves otherwise.
- Never treat a zero-filled ROM region or table entry as free space without provenance or runtime evidence.

### Runtime record and command candidates

- Preferred live record architecture is natural PC `$07` at
  `$7E2830-$7E287F`, after relocating the complete vanilla compatibility block
  to candidate `$7E2CA0-$7E2CEF`.
- `$7E2CA0-$7E2CEF` is not yet declared free. It has static bounds and
  loaded-field/menu-entry canary evidence, but the remaining menu, battle,
  save, New Game+, attract, and reset matrix is mandatory.
- Proposed Schala action IDs are `$80-$90`; `$7C-$7F` remain untouched and
  `$F0-$FF` remain the battle marker family.
- High action IDs are safe only through the proved descriptor/queue transport.
  Every signed check and direct table index listed in
  `docs/schala_command_namespace_architecture.md` must be adapted.
- Candidate Project Epoch player-Tech package selectors `$80-$8F` are a
  separate, explicitly unbound policy namespace. Numeric equality with
  Schala action IDs creates no mapping; an extended action-config record must
  bind config byte 0 deliberately.
- The source-only package-bank adapter v0 preserves the canonical `$00-$7F`
  resolver path and host-models both `$A0B3` branches, all 16 owner bits,
  exact word-write footprints, and bank-qualified direct entries. It approves
  no hook or allocation. Command `$1E` still forces nested scripts into bank
  `$CE`, and config bytes `+3/+4/+5` retain independent fixed-bank auxiliary
  readers. The native `$1E/$1F` handler semantics are already decoded; do not
  repeat that work. The general lossless command grammar/canonical stream
  census is now complete-static across 2,173 direct and 59 fixed-`$CE` nested
  entrypoints. Its reviewer-encoded width interpretation is pinned to the
  canonical handler corpus; its hashes do not auto-derive semantics. All
  nested forced-fallthrough traces reach `$1F`, but 24 contain conditional
  return `$21`, and one exact four-byte descriptor/stream dual use is occupied,
  not free space. The final v0 expanded-package decision is strict decoded
  `$1E` exclusion for flat direct streams. Raw byte scans are never authority:
  an operand may equal `$1E`. Every future authored package must pass both
  descriptor masks, all suffix/shared entrypoints, exact disjoint named spans,
  complete token ownership, and terminal `$00` under the interpreter-pinned
  validator. The adapter's cross-bank `$1E` refusal remains intact, and
  auxiliary fixed-bank readers remain separate gates. The canonical four-byte
  descriptor/stream dual use remains occupied canonical data; newly authored
  Epoch descriptor/stream overlap is forbidden. No production selector is bound.
- `BA-SYMBOLIC-HIGH-PACKAGE` now has one source-only, terminal-only test
  package under an explicit local selector-`$80` mapping. Its synthetic bank
  `$42` descriptor/stream spans are test identities, not allocations. It
  reconstructs canonical action-config row `$01`, replaces only byte `+0`,
  and proves `+1..+6` equality; that donor does not assign Schala effect
  semantics. Both masks preserve the repeated direct pointer across all 256
  `$A0B3` values in the host model. All 128 canonical selectors remain
  equivalent and all 16 default high selectors remain unbound. This proves
  no native helper, animation, action binding, hook, or logical PC `$07`.
- The original 537-byte package helper now passes `BA-NATIVE-HELPER-CONFORMANCE`
  at `verified-runtime`, strictly synthetic scope. Three full Mesen runs pass
  879 cases each: two at `$7F8000` have identical traces; one at `$7F9000`
  proves that second placement. The v0 helper accepts only diagnostic WRAM
  source banks `$7E/$7F`, and its registry, scratch, stack, and tails are
  synthetic fixtures, not game ownership. Final CPU state, exact ordered
  publications, complete WRAM diffs, and unchanged input hashes pass. This
  does not prove expanded-ROM access, an actual resolver hook, game interrupts,
  command execution, or PC `$07`. Keep production selectors unbound. Resume
  at `BA-NATIVE-INTEGRATION-DESIGN`; do not repeat the completed synthetic
  proof without source drift or a new failing boundary.
- The clean-ROM primary resolver observation now repeats identically in two
  isolated Mesen runs: one ordinary PC type-2 invocation, config/selector
  `$08`, branch `$0000`, entry SP `$06D8`, return words `$432A/$40AF`, eighteen
  exact ordered publication bytes, and paired action-completion latch reads.
  This is checkpoint-bounded vanilla runtime evidence, not high-selector
  integration or alternate-branch proof. Preserve the completed observation.
  The separate canonical alternate observation also repeats identically from
  the pinned imported-save Spekkio checkpoint: Magus Black Hole selector `$37`,
  actual `$AE94=$40` write/readback, branch `$0040`, 42 ordered publications,
  and completion within that action. This is a normally completed immune-target
  action, not transaction cancellation. Documentary screenshots differ while
  the 3,783-record CPU/data-flow traces match; preserve that distinction.
  Integration design must separately establish cancellation, expanded-ROM
  reads, and scratch/interrupt ownership. Synthetic `$7E4000` has a proved
  vanilla menu/overworld collision and must not be adopted as game scratch.
  The terminal-only symbolic stream does not by itself complete an action;
  the caller also waits on `$9876` and `$5D9B`. See the developer log and
  `docs/DATA_MAPPING_CORRECTIONS.md` before adopting an old annotation.
- The separately versioned 676-byte ROM-source helper now passes two identical
  1,454-case synthetic Mesen runs using actual CPU reads from banks `$41/$42`
  of the unchanged original SHA benchmark. Both masks and every direct target
  are preflighted before publication. Complete observed helper PC sequences,
  ordered reads/writes, final CPU state, full WRAM diffs, and unchanged input
  snapshots pass. Those descriptor-shaped original bytes are not certified
  battle streams. The helper still executes in synthetic WRAM and uses the
  known-unsuitable `$7E4000` scratch fixture; no ROM code placement, immutable
  production registry, game hook, interrupt ownership, or selector is approved.
  Preserve v0 and v1; the separate v2 stack-frame design is the next temporary
  storage architecture, not an approved game-stack allocation.
- The separately versioned 577-byte stack helper now passes two identical
  2,980-case normal synthetic Mesen runs. Its 42 locals are S-relative, with
  eight saved context bytes and 52-byte deepest helper contribution. Final
  values are staged before releasing locals. Every stack access owns an
  observed instruction, required post-SP-change observations are complete,
  and every final WRAM difference matches its last observed CPU write and
  exact setup baseline. Retired `$7E4000-$7E4080` remains unchanged. The five
  tested entry SPs include exact helper-only floor/refusal boundaries, which
  have no interrupt reserve. Preserve this normal-only v2 proof; it approves
  neither game stack ownership nor interrupt safety. See the v2 report.
- The original package cartridge separately assembles that unchanged include
  in ROM at `$410000` with immutable registry `$430000` and target lists
  `$430100`. Four certified terminal-only test bindings `$80-$83` and twelve
  unbound rows remain diagnostic identities. The separate v3 now passes two
  identical 3,184-case normal Mesen runs: actual helper execution at `$410000`,
  ordered descriptor/registry CPU reads from `$42/$43`, unchanged immutable
  inputs, complete WRAM write/diff reconciliation and stack liveness. Preserve
  v0/v1/v2 and this v3 proof; none approves a game allocation or interrupt
  policy. Pointed terminal streams are certified but not executed. The source-
  pinned Mesen NMI request design uses a real `$4200` enable edge at natural
  VBlank; it is a debugger register event, not a CPU store or fabricated frame.
  Its original Lua inventory incorrectly required `ppu.nmiScanline`, which
  Mesen explicitly excludes from Map serialization. Follow the numbered v2
  phase contract: observe the natural latch transition and the next public
  scanline. MAP-010 pins our incorrect published claim, contrary source, and
  failed preparation pilot. Preserve the historical v1 auditor/reference.
  Preserve these distinctions and the existing production-default unbound set.
- The separate original-NMI experiment now passes two identical 224-case
  runs of the unchanged v2 helper at synthetic `$7F8000`, using the original
  minimal handler at `$008020`. Real emulated `$4200` edges produce four-byte
  hardware frames, vector reads, exact handler/RTI preservation and complete
  WRAM write reconciliation. The actual native ledger is distinct from its
  derived interrupt-free helper projection. TCS boundaries include both the
  pending-interrupt implied-address idle read before TCS and hardware dummy
  read after TCS. The observed minima `$1FB4/$069D` belong only to this fixed
  matrix. No ROM-code preemption, normal-game handler, nested interrupt or
  game-stack ownership is proved. Preserve the accepted pair and its pilots.
- A separate repeated clean-ROM context observation records 2,402 paired
  interrupt entries/pre-RTI snapshots per run and one PC-scoped NMI scene
  clear with an actual write and later readback. No interrupt enters its short
  canonical resolver interval of 4,244 master clocks / 548 CPU-cycle-counter
  increments. The recorded minimum handler SP `$06A2` is sampled, not the
  whole stack floor. Use the full serialized `memoryManager.masterClock`;
  Mesen's generic `masterClock` is only its low 32 bits. Saved IRQ I=0 is an
  observation, not a universal precondition: a previously sampled IRQ can
  remain pending across SEI. This proves no helper preemption behavior.
- The separate read-only normal-NMI observer now has two identical full
  traces over five selected post-publication intervals. Each interval reaches
  34 bytes below its post-hardware-entry SP, 38 including the existing frame.
  Complete observed WRAM reads/writes and final snapshots reconcile; all
  declared publication ranges have zero observed accesses. This is a selected
  runtime observation, not a whole-NMI, helper-preemption or physical stack
  ownership proof. Preserve its accepted pair, pilots and failed earlier
  serialization run. The stronger validator rejects unverified indirect
  pointer domains; the collector streams bounded events and fails directly.
  See `docs/normal_nmi_stack_observation_v1.md` and its metadata auditor.
- The game's busy byte is not a helper lock: IRQ increments it and then
  unconditionally clears it, while the NMI busy route has already changed
  hardware configuration and skips normal frame services. The reviewed
  67,112-clock helper envelope applies only to the exact original-cartridge
  small registry, fixed entry premises, no DMA/HDMA, no interrupts or memory
  corruption. The general 32-target model is 243,202 clocks. Neither is a
  game admission certificate. Use the phase-specific strategy in
  `docs/schala_package_interrupt_strategy_review_2026_10_03.md`.
- A late resolver refusal is not queued-Tech cancellation: the vanilla path
  prepares effects and charges participant MP before animation, then applies
  pending results after normal animation return. The candidate preflight is
  before `$C1:BBD4`; reusing `$C1:BC5A` still requires valid participant,
  queue, finalizer-table, CPU, and stack context. `$C1:BDB3` is shared by
  successful and failed Tech paths, not a cancellation/refund API.
  A repeated successful canonical transaction now observes the candidate
  pre-effect boundary, three MP calls with only participant 0 charged 20,
  eleven first HP stores/readbacks, shared finalizer, queue release and actual
  caller. Its ledger covers declared watched ranges only, not full WRAM;
  later HP clamps and snapshot-only target clearing retain their limits.
  A separate repeated natural Cure refusal now verifies that a living queued
  target can die before resolution: actual death/clamp, `$AF23=1`, unchanged
  HP/MP during refusal, exact 22 watched cleanup writes, actual caller return
  and later actor readiness. This is a vanilla failure lifecycle, not a new
  cancellation adapter. It exits before the successful route's AE/mask setup;
  cleanup from a new rejection at `$C1:BBD4` remains unproved. At the earlier
  `$C1:BB8B` failure boundary, AE fields still belong to previous work.
- The source-only canonical-donor preflight planner now preserves those two
  exact contexts. It changes only config row `$08` byte `+0` under an explicit
  synthetic selector-`$80` association; bytes `+1..+6` remain source-equal.
  Its pure function returns a qualified request, and the separate read-only
  auditor revalidates the accepted trace pairs and both full command-policy
  masks. No caller certificate is trusted. All default high bindings remain
  absent; native cleanup, action completion and integration flags stay false.
  Preserve the older symbolic donor-`$01` proof independently.
- The bounded completion contract proves command `$00` clears its owner-active
  byte without incrementing `$9876`. The direct default handler increments
  that byte modulo 256 when `$A3D1=0`; with `$A3D1!=0` and D=0 its TDC-driven
  pointer advance is zero, including real same-value DP stores at `$E6-$E9`.
  MAP-011 cites the upstream consume annotation and contrary canonical spans.
  All 70 direct default-handler opcodes are excluded by the existing v0
  authoring policy. This does not close every other command's indirect or
  aliased completion effects. No completion stream/policy is installed.
- The separate completion-witness reuse audit revalidates the complete accepted
  transaction pair and connects 516 zero-counter waits, the actual `$9876`
  increment, caller snapshots, separate `$5D9B` check, cleanup and the same
  queue caller. All eight actual latch writes have recorded snapshot readbacks.
  Owner-stop entries only calculate `$7E5DB0/$7E5DAF`; their stores/readbacks,
  the encoded default-family opcode and script-pointer changes were not
  captured. This is existing vanilla evidence, not a high-package completion
  protocol or new native run.
- The scene-input prefix proves B=0 only before the first indexed command
  reached after tick setup under M1/X0/D0. The continuation after an unmodeled
  command return and a standalone slot entry retain unknown B. The 122
  reviewed physical cells are not a complete legal domain: all 127 syntax
  indices are recorded, and `$FA-$FE` overlap occupied `$F9` handler code.
  Likewise 255 hypothetical non-`$FF` script IDs are not a legal rooted corpus.
  Prove producer domains and each selected handler's return-B/width contract
  before extending this to full scene or NMI closure.
- The normal busy-zero NMI prefix now establishes A=`$0080`, X=`$002B`,
  Y=`$CC90`, D=0, DBR=0 and M1/X0 at its first `$CD0C95` call, from arbitrary
  symbolic entry bytes across all four native initial M/X combinations.
  The 43-byte MVN and later TDC/PLB sequence are explicit. Its conditional
  16-byte stack count is not a whole-NMI or physical ownership bound.
  The mode dispatcher's 8-bit ASL makes `$80-$FF` alias `$00-$7F` under B=0;
  256 hypothetical inputs select 128 physical cells. The first three cells
  and occupied successor wrapper do not prove the complete legal mode domain.
- The two reviewed mode-body targets now have a separate additive composition:
  `$CD09F1` closes direct M1/X0/I1 typed-stack control flow with 12 additional
  bytes below entry, or 14 including its near frame. Eight previously closed
  callees and the full unchanged walker agree. `$CD088D` remains open at
  indexed JMP `$CD06B9`; its encountered local peak is not a bound. Neither
  result proves D/DBR values, physical aliases, DMA or the whole NMI.
- A separately numbered reuse audit connects the accepted context pair to
  1,201 mode-one snapshots with all twelve JSL/saved-register bytes matching
  their same-NMI entry, plus 3,097 scene snapshots in 657 NMI contexts.
  Every observed scene index has B0; 44 command values are reconstructed
  through pinned static recipes. They are not captured stream/pointer bus
  reads or a complete legal domain. The 12/24-byte SP deltas start at the
  recorded post-hardware-entry SP; sampled minima are not full low-water marks.
- The original immutable-ROM timing calibration passes two identical
  22-group traces and unchanged v3 helper validation. Its 92 scheduling rows
  are measured-delay inferences for the separate v4 NMI experiment; they do
  not prove that the scheduled interrupt actually occurs in VBlank. The
  calibration report/source/reference are frozen and guarded by v4; append
  later review receipts externally rather than changing those pinned bytes.
- The separate scroll-input value proof inlines all relevant direct callees
  from `$CD088D` with unknown B, D0 and DBR0. Paths reaching `$CD0929` before
  the explicit `$CD0907` cut have B0/D0/DBR7E and the exact near frame.
  The four scroll cells have conditional local stack contracts; `$CA92`
  values, the cut route and target-return values remain separate obligations.
- The combined original-ROM/NMI helper proof now passes two identical
  152-case traces with immutable ROM code/data, actual native interrupt
  frames, RTI continuity and complete WRAM reconciliation. The declared
  allocation/JSR/release/PLP/JML windows reach a 59-byte combined peak with
  the original minimal handler. All 52 source/staged identities and 45
  archived sources are checked. This is synthetic scope, not the game's
  full NMI/IRQ, physical stack ownership or production integration. Preserve
  the rejected earlier run and its narrowly source-owned 38-clock sampled
  clear witness; the generic 32-clock rule remains unchanged.
- The scene-handler conditional census covers the 122 reviewed B0 cells and
  121 distinct targets. A separately versioned decoder closes 114 targets;
  seven remain at indirect dispatches, including the shared `$B5/$B6` target.
  All closed returns have M1/X0/I1. The largest closed handler's 16 additional
  bytes are not a whole-dispatcher or NMI bound. B/D/DBR return values, legal
  domains and physical memory/stack aliases remain open in that packet.
- The additive scene-return value model traverses all 114 closed targets
  under B0/D0/DBR7E and M1/X0/I1, retaining all 65 previously supported
  projections. It proves B0/D0/DBR7E returns for 111; `$CD1805`, `$CD19B1`
  and `$CD2460` retain unresolved B values while D0/DBR7E remain proved.
  This is conditional per-handler evidence, not a global scene-loop ABI.
- The separate scene-values v2 refines exactly three M16 LDA/taken-BEQ
  edges, tracking the actual immediate predecessor and retaining both
  successors. All 114 previously closed targets now prove B0/D0/DBR7E;
  v1's conservative 111/3 result remains a byte-reproduced prerequisite.
  This does not include the seven original indirect targets or establish
  a complete scene-loop ABI. No general stale-zero-flag assumption is allowed.
- The separate scene-command `$82` proof closes its eight subdispatch
  targets from independent parameter reads. B0 gives X=2*(q>>5), while
  the earlier count store uses (p&31)+1. Nonzero hidden B is preserved,
  not silently truncated. All eight conditional targets return A0/B0/D0/
  DBR7E and M1/X0/I1 with no stack beyond the inherited two-byte near frame.
  This scene opcode is unrelated to a Schala action or package selector.
  Memory aliases, producer lifetime and whole-NMI closure remain open.
- Scene `$8C/$8D` each has four conditionally reviewed subdispatch cells:
  B0 and (parameter&$7F)<4 are required. Their 8-bit ASL discards parameter
  bit7 while X16 TAX retains hidden B. All eight leaves return A/B0/D0/
  DBR7E with the inherited near frame only; B0 alone still allows 128
  physical cells. Parameter `$04` overlaps occupied body instructions.
- Scene `$88` has the same conditional four-cell predicate, but ordinal3
  (`$03/$83` aliases under B0) returns A=$FF00 and B=$FF. Its actual RTL/RTS
  continuation preserves that result. Ordinals0/1/2 return A=$00FF/B0.
  Exact JSL3+indexed-JSR2 adds five bytes below scene entry, seven including
  its near frame. This proves no legal parameter3 producer or vanilla runtime
  bug. Never generalize the 114 direct-target B0 result to this handler.
- Scene `$80` has 29 physical words before its first selected code body;
  27 targets have conditional B0/D0/DBR7E returns and two remain explicit
  MVP/ADC-dp-X frontiers in the preserved v1 packet. Its annotated 214-byte
  incbin contains a completely decoded 156-byte code suffix, not 107 proved
  legal entries. The wider 128-cell B0 census is hypothetical only.
- The additive scene `$80` remaining-returns v2 packet closes those two
  conditional frontiers without changing v1. MVP completion leaves B=$FF
  until later TDC; the other routine temporarily uses D=$0A00 and explicitly
  restores saved D0 on both returns. All 29 reviewed physical targets have
  conditional B0/D0/DBR7E/M1X0I1 returns, with at most seven additional
  bytes, nine including the inherited near frame. Legal input domains,
  effective memory/stack aliases, termination and whole-NMI remain open.
- Scene `$8B`'s helper has exact CLC/failure and SEC/success return paths.
  Only success establishes B0 before the caller's dispatch; failure can
  retain unknown B and exits. Distinguish q's preserved high bit in the
  selector-source index from z's discarded high bit in the final index.
  Two of six reviewed targets close; four retain their own `$CEE7CC`
  pointer producers. Never reuse the B5/B6 pointer proof by jump address alone.
- The separate scene `$8B` copy-producers v1 packet proves conditional
  emitter returns and three distinct count/pointer producers for those four
  stubs. Exactly 393,216 CPU projections cover two q-parity representatives;
  full-q source use is separately factored and q=2/3/6/7 aliases refuse.
  Each producer has 64,414 safe-or-skipped r/s pairs and 1,122 outside the
  proved suffix domain; shortened variants skip 291 zero-count pairs. Their
  typed copy-return chain is nine bytes including the scene near frame.
  Zero-copy skip still enters the half-fill continuation, whose effective
  destinations and termination remain outside v1. Legal domains, physical
  memory/stack ownership and full scene/NMI closure remain unproved.
- The additive scene `$8B` half-fill v1 packet proves its local fixed-target
  recurrence: s1..255 causes s word stores; s0 causes 16,384 word stores and
  one X wrap, even when the earlier copy skips. Absolute-X word addressing
  carries into bank `$7F`. Both DP45 setup stores are counted. The `$380`
  comparison interval fits exactly s1..224 and is not an allocation. Copy-safe
  s225/226 examples reach another canonical base or a known IRQ destination;
  they prove source-use overlap, not a runtime collision. Local own q/CAAB
  writes do not alter the initialized loop, but defeat stronger lifetime
  assumptions. The proposed 8A/AB/8B writer sequence is not a rooted legal
  script or whole-path ownership proof. Preserve the older copy packet.
- The B5/B6 copy-pointer producer is separately proved under stable byte
  inputs r/s, CAAA=0, native M8/X16, D0/DBR7E and binary arithmetic. Its
  signed count n spans -33..222; 64,414 of 65,536 pairs select the proved
  physical copy sequence, while 1,122 do not. The physical 256 pairs/257
  suffixes differ from 223 producer-admitted safe suffixes. The typed
  11-byte return chain is conditional; legal producers, effective memory,
  stack ownership and complete B5/B6 closure remain unproved.
- The normal-NMI busy-flag fast path is statically proved for all four native
  M/X combinations with 13 bytes including its hardware frame. The separate
  ten-region census retains 44 original callee frontiers and explicit conditional
  return contracts. The separate v2 direct-callee walker now closes 25 of 32
  distinct direct contracts, covering 34 of 44 original sites. Ten sites
  remain open at reset or indexed dispatch. Its typed stack bounds assume
  non-stack writes do not alias saved frames; they do not establish physical
  ownership. Reset explicitly replaces SP with `$06FF`, not a balanced return.
  Full normal-NMI and global nested-interrupt bounds remain
  null. The conditional 40-byte route is not a universal bound; leading/trailing
  zero-busy windows, callee closure, DMA aliases, alternate NMI and game stack
  headroom remain unresolved. See `docs/schala_package_normal_nmi_v1.md`.
- The bounded direct battle-IRQ CPU closure now covers 401 instruction starts
  in 404 width contexts, with balanced near/long calls and 35 bytes maximum
  stack use including the native four-byte hardware frame. NMI nesting,
  data-dependent DMA sources, the complete NMI tree, and global stack
  headroom remain unproved. The two apparent `$AAEB` writes in the old
  `$FD:E21B/$FD:E247` annotations are 16-bit immediate operands, not writes.
- The additive IRQ memory/register model preserves symbolic A/B/X/Y/D/DBR
  and exact typed frames across all four native initial M/X combinations.
  Its 109 ordinary CPU-write contexts resolve to 298 physical WRAM bytes,
  disjoint from the explicitly proposed helper stack, DP and publication
  envelopes. The 35-byte IRQ depth composes to SP `$0681` only under the
  declared `$06D8` helper-entry plan and alias assumptions. This proves no
  physical stack ownership, DMA destination safety, NMI nesting, publication
  reader isolation or global interrupt bound.
- The separate IRQ manual-DMA7 destination proof checks all twelve request
  sites and their ordered CPU configuration writes. Each establishes DMAP7
  $41, BBAD7 $18, size128 and exact byte STY MDMAEN=$80, requesting only
  $2118/$2119 VRAM-port writes. Other source reads, pending DMA/HDMA,
  interleaving, completion and timing remain open. Nonzero hardware-register
  mirrors refuse per byte; a word-high-byte crossing cannot bypass that
  guard. This does not convert the destination certificate to stack ownership.
- Proposed Schala item IDs are `$E8-$EE`, with `$EF-$F1` reserved. They are
  `verified-static` as unclaimed by canonical US Rev0 location events after
  all 513 pointer entries and every valid referenced script were audited.
  This is not proof that the IDs are globally free; do not install their
  records until the remaining item adapters and runtime matrix pass.
  `$F2+` is rejected by the vanilla sanitizer, and `$F0-$FF` also overlaps the
  battle marker family.
- The allocation-neutral Schala item overlay uses seven `$20`-byte v1
  descriptors (`$E0` bytes total). Its description and visual pointers remain
  zero/unbound; the table is not ROM-installable until named expanded
  allocations and every classification adapter exist.
- The Schala progression overlay is an original `$48`-byte Project Epoch
  descriptor, not a vanilla `$50`-byte character record. Its learned-single
  mask is high-bit-first (`$E0` for the three recruitment techs). Do not emit
  a full record or install the overlay until record bytes `$01/$02`,
  experience/current-stat initialization, growth/TP readers, equipment null
  translation, save/load, and balance replays are resolved. The private g1
  diagnostic installs only the 23 growth bytes, not the overlay.
- Vanilla has exactly seven `$50` initialization records. The normal `$280`
  seed is seven records plus the `$50` compatibility span, while the
  attract/demo path loops over eight destinations using only seven HP/MP
  source rows. Record `+$01` low flags and `+$02` bits other than `$01/$10`
  remain unmapped; do not copy Magus's `$42/$80` seeds into Schala.
- Schala's growth/progression arrays use the runtime-confirmed order Power,
  Stamina, Speed, Hit, Evade, Magic, Magic Defense. Vanilla base/live record
  stats instead use Power, Stamina, Speed, Magic, Hit, Evade, Magic Defense.
  Keep these schemas separate; the older disassembly's Magic-before-Hit
  growth-table label is misleading, but that order is correct for base/live
  record fields. See the corrected character data map.
- The ten current original gameplay frames compile into ten native-shaped
  `$28`-byte records and an 81-tile packet with exact host reconstruction.
  This is a partial packet foundation only: do not claim a complete animation
  blob, production ROM allocation, expanded-bank read, battle sprite, or PC
  `$07` runtime sprite from it. A private supported-Lucca-slot replay verifies
  only the first four cardinal records after Continue/load and field movement.
  Vanilla field loading copies only twelve character-specific colors;
  Schala's indices 13-15 require the audited but still uninstalled `$FFFF`
  full-palette adapter.
- The first-pass private visual provider now derives the canonical Schala NPC
  family from the user's pinned clean ROM at build time. It has 23 exact
  `$28`-byte records, 79 fully referenced tiles, four aligned 36-byte primary
  animation blocks, and the native twelve-color palette. Extracted bytes stay
  ignored under `private/`; only metadata and hashes may be source-controlled.
  Two fresh current-bsnes diagnostic runs and two matched clean controls now
  verify this provider through Lucca's supported field path across bounded
  four-direction and run movement, with deterministic endpoint frames/states
  and intact compatibility canary, guards, roster, joined mask, and Epoch
  name. This is still supported-slot compatibility evidence, not reusable art,
  a complete PC packet, a production allocation, or logical PC `$07`
  evidence. It must leave NPC `$09`, entries `$07/$08`, `$E4:F023`, and all
  Epoch data unchanged. The original Project Epoch art remains preserved as
  deferred replacement-art research pending a deliberate Chrono Trigger-style
  redraw.
- An independent additive audit now proves that those ten frames plus the six
  existing Glass Focus body poses fit one 16-record, 91-tile native-shaped
  partial packet with exact reconstruction, while preserving the complete
  ten-frame graphics and assembly streams as prefixes. The ordinals are
  provisional source order, not engine animation IDs. It adds no Focus
  inserts, audio, animation pointers, allocation, action/item binding,
  runtime sprite, or PC `$07` claim.
- The canonical animation semantic contract is now mapped far enough for
  source-role authoring, not installation. Engine facing values `$00-$03`
  have verified-static dispatch order; their documented names are
  up/down/left/right. The existing source-art order down/up/left/right is a
  separate namespace and must not be silently reordered. Entrypoint `N`
  begins at `N*4`, but four bytes is an entrypoint stride, not a fixed record
  length; overlapping/suffix sequences are valid only when shared primary and
  auxiliary tokens agree.
- `$E4:2800` is the auxiliary timing/control pointer table, not graphics. Each
  vanilla PC auxiliary contract is one primary-facing span. Magus is bounded
  only through `$E4:AFB4`; `$E4:AFB4-$E4:B5FF` remains unclassified and is not
  free space, while table entries at `$E4:B600` and `$E4:B614` prove occupied
  successor timing data. Do not infer visual semantics from a fixed numeric
  field/menu/battle anchor.
- A hardened tracked native-Mesen launcher/collector reproduces only the field
  relation between main-frame and timing streams: Magus/right-facing selector `$01`
  reads `$10-$15` with six `$07` delays and resets on timing zero before the
  following primary `$FF` is fetched. This is exploratory, checkpoint-bounded
  evidence, not a Schala, PC `$07`, expanded-bank, allocation, or save-safety
  proof. The tracked code contains no raw trace or game artifact. Raw traces,
  ROM/SRAM/state files, screenshots, and emulator binaries remain ignored and
  must never enter source control.
- The canonical location-event animation census now inventories all 10,637
  encoded `$AA/$AB/$AC/$AE/$B3/$B4/$B7` sites and the complete 116,064-entry
  direct-function topology. Because 2,269 function entries leave their nominal
  physical owner, identity context uses an incoming direct-entry marker
  closure. Its 927 PC-only-marker, 23 mixed, and 1,794 no-PC-marker source
  owners are a syntax-only possible-context overapproximation. Calls, jumps,
  fallthrough, startup replay, loader lifetime, party state, and runtime
  reachability remain unresolved. `$87` is orthogonal, and generic `$80/$81`
  operands outside `$00-$06` are never promoted to a vanilla PC, Epoch, or
  Schala by the auditor.
- Recruitment party operation 1 is not a capacity-safe append: with three
  active PCs it replaces slot 3 and moves the displaced PC to reserve. Require
  an explicit open-slot helper; use reserve registration on the full branch.
- Vanilla naming ID `$07` is the Epoch at `$7E2C4D`, and dialogue PC-name
  entry 7 is null. Schala requires independent live naming, entry, dialogue,
  save, and load adapters; never route her through the vanilla ID-7 name path.
- Apply Schala's retained/reset New Game+ sidecar policy at the partial loader
  before any recruitment-graph state test. It is not a location-event query.

## Retired mistakes

- Do not use active-party byte `$08` for Magus2/Gaspar.
- Do not overwrite graphics table entry `$07` or `$08` as architecture.
- Do not use file `$0D400E` as a free eighth-character attack byte; it is
  shared by PC `$07` normal-attack indexing and Crono critical-attack indexing.
- Do not rewrite `$07` to `$06` in WRAM as architecture.
- Do not treat duplicate Magus as Phase 1 success.
- Do not treat a booting ROM as proof that a hook site or zero run is safe.
- Do not claim save record `$0480` is safe because it is zero-filled in one save.
- Do not use `$CC:63F6-$CC:642F` as code space. Static reconstruction proves
  it is inside `EnemyRewardTable` (`$CC:5E00-$CC:64FF`).
- Do not treat a runtime-only WRAM edit as save-safe. The clone hook's
  `$7E2832/$7E2839` writes structurally map to slot `$0432/$0439`; use a
  disposable SRM and do not save.
- Do not extend a ROM action table in place across its documented end.
  `$80` aliases occupied target/animation data in several vanilla tables even
  though the queue transports the byte unchanged.
- Do not publish a valid v1 sidecar or infer its physical origin from the
  16-bit vanilla checksum.
- Do not treat a PC `$07` preclear before full load as sufficient. Vanilla load
  can restore exact `$07` roster bytes and joined bit `$01`; normalize or
  validate them after the copy and before party consumers.
- Do not rebind or write a New Game+ v2 sidecar at `$FF:FB3B`. That boundary is
  load-only; stage live retain/reset state and bind it after a later finalized
  normal save.
- Do not describe the unkeyed v2 SHA-256 as authentication or rollback
  protection. It is a collision-resistant exact-slot integrity binding.

## Current milestone

[Dream Tech mastery on the private p2 diagnostic](docs/pc07_dream_mastery_v1.md)
is verified for four independent prepared starts, and
[all four of those Techs cast](docs/pc07_dream_casts_v1.md) after fresh loads.
[PC07 levels up](docs/pc07_level_up_v1.md) on g1, a guarded private derivative of p2 with
only her growth numbers installed, and [healing events restore her](docs/pc07_party_heal_v1.md)
on h1. [She has a victory pose](docs/pc07_victory_v1.md) on v1. [Every menu page works with
her](docs/pc07_menus_v1.md) on m1, which also fixes three menu crashes that the earlier private
builds keep. The next step is saving and loading any party formation. Use the
[current handoff](docs/CURRENT_HANDOFF.md) and
the [mastery](references/pc07_dream_mastery_v1.json),
[cast](references/pc07_dream_casts_v1.json),
[level-up](references/pc07_level_up_v1.json),
[healing](references/pc07_party_heal_v1.json),
[victory](references/pc07_victory_v1.json) and
[menu](references/pc07_menus_v1.json) reports. This evidence does not
promote a production hook, change the public download or authorize a ROM
write. The earlier design gates below retain their historical scope.

## Earlier foundation milestone

The supported seven-PC Magus-over-Lucca diagnostic has exposed the principal
character-data assumptions and its unsafe runtime shim is retired. A separate
private Schala-over-Lucca smoke verifies the partial original cardinal packet
without claiming PC `$07`. A second private supported-Lucca diagnostic now
verifies the canonical-ROM-derived Schala NPC-family provider with explicit
animation-entrypoint fallback and no source-controlled extracted bytes.
Current work remains the evidence-gated Schala PC `$07` foundation: finish the
remaining adapter/runtime matrix while keeping final replacement art original
and provenance-backed. The current 16 original body frames are packable but
remain natively unbound. The stream shape,
fixed-bank setup/reader sites, and minimum automatic/menu/battle anchors are
now mapped. The complete encoded location-event operand census and its direct-
entry topology are also mapped, but its inter-object control-flow and loader-
lifetime model remains unresolved. The battle action-package census and
source-only bank-qualified direct-entry adapter are now complete at the host
model level while every production high package binding remains absent.
`BA-SYMBOLIC-HIGH-PACKAGE` is complete as a source-only host proof, and
`BA-NATIVE-HELPER-CONFORMANCE` is complete in the isolated synthetic Mesen
matrix. The current gate is `BA-NATIVE-INTEGRATION-DESIGN`. Exact primary and
alternate resolver observations, natural success/refusal transactions, ROM
code/data access, stack-local helper execution and combined original-NMI
preemption now have separate completed evidence. Remaining integration work
is named production placement, actual game interrupt/stack and publication
ownership, intentional action completion, and native cleanup for a new
preflight refusal.
The ordinary primary resolver and its completion latches now have a repeated
clean-ROM observation. A separate repeated Black Hole/Spekkio observation proves
the canonical alternate branch from its pinned imported-save checkpoint;
the high-selector integration and refusal lifecycle remain separate obligations.
The lossless battle-command
grammar/canonical stream census and strict flat-direct decoded-`$1E` exclusion
policy are complete at `verified-static`, reusing rather than repeating the
decoded native `$1E/$1F` handler semantics. Every default `$80-$8F` selector
remains unbound; high associations exist only inside the symbolic and native
synthetic proof fixtures. The stronger
location-event contextual model and complete source-role/facing inventory
remain explicit later gates. The historical 537-byte helper was proved only
in synthetic WRAM. Its separate 577-byte stack-local successor now executes
from an original diagnostic cartridge in two 3,184-case normal runs and two
152-case runs with a minimal original NMI. Those completed scopes must not
be described as WRAM-only or as actual game-NMI integration. No production
placement, hook, scratch ownership or game integration is approved.

The clone diagnostic must separately account for:

- field and battle sprite source tables;
- runtime character record;
- portrait tiles and palette;
- single-tech names, targeting, properties, MP costs, and animation/effect selectors;
- normal-attack selector;
- menu element icon;
- tech-learning state;
- save-select, menu, roster, field, and battle timing.

No production eighth-character patch is allowed until trace evidence identifies each subsystem's input ID, computed index or pointer, data source, and safe hook point.

## Evidence labels

- `verified-static`: proven directly from the canonical clean ROM or deterministic builder output.
- `verified-runtime`: reproduced in an emulator with recorded inputs and hashes.
- `documented`: supported by a cited technical source but not independently traced here.
- `hypothesis`: plausible and explicitly awaiting verification.


## October 3 additive phase checkpoint

The separate resolver-phase v2 observer now has two identical actual-game
traces with 2,261 records and 161 required engine fields per record. Eight
complete early contexts between pre-effect and resolver are individually
reconciled to the accepted context trace, then a named validation projection
reuses frozen v1 checks for the following IRQ/NMI pair. Preserve the rejected
v1 pilot and its explicit earlier-interrupt refusal. All original rows remain
in the native trace; the projection is not interrupt-free execution evidence.
Both scene gates have directly owned data-read witnesses. The actual 4,244
master-clock resolver interval remains unchanged. All eight HDMA channels are
enabled and unfinished at resolver entry; no pending transfer at that snapshot
does not prove absence of later stalls or table reads. Internal IRQ h/v counters
and relevant overclock settings were not captured. Neither timer211 with PPU
line119 nor the historical handler-entry subtraction certifies a deadline.
The original helper has not been inserted into the game. Keep all production
hooks, allocations and high bindings unapproved. See the current handoff.

## October 3 conditional HDMA checkpoint

The additive HDMA v1 source/reference preserves the earlier timing packet.
Generic service costs at most 472 clocks and initialization 216 under the
pinned model. The fixed-v3 helper has a 144,088-clock coarse envelope,
106,689 with at most one initialization, and 106,342 with initialization
excluded at the observed phase. These are conditional static bounds, not
measurements or admission certificates. Every finite-prefix argument requires
minimum 1,360-clock lines and 262-line frames as explicit premises; arbitrary
nonnegative extra-scanline settings can wrap uint16 cached thresholds.
Actual settings/cache binding, IRQ request phase, HDMA source-read isolation,
rendering equivalence, wrapper cost and game ownership remain unproved.
Preserve the published collector and reference. The next observation needs
internalRegisters.hCounter/vCounter plus a post-load line-0-to-line-1 cache
refresh witness under guarded zero extras. No late rejection after MP/effect
preparation is authorized. No production hook/allocation/binding is added.

## October 3 additive counter/cache checkpoint

The separate resolver-phase v3 now has two identical 2,263-record traces with
163 engine fields. Internal IRQ H/V at resolver entry are 186/119. Exactly
two added fields and two cache-witness rows project to the complete unchanged
v2 trace. The post-load line-zero crossing occurs inside historical normal-NMI
context 1, not the main thread; preserve the rejected pilot. Zero extras are
explicit CLI arguments, but hidden cache values are not directly observed and
the valid-source-state bootstrap premise remains. All 178 phase tests pass.
Artifact consistency is not authenticated execution against fabricated
receipts; actual process launches are separate coordinator/tool evidence.
Next prove IRQ request transitions independently of handler-entry latency;
HDMA source/read rendering isolation, wrapper cost and physical stack ownership
remain open. No game helper, hook, allocation, selector or PC07 is approved.
See docs/schala_package_resolver_phase_v3.md and the external review note.
