# DaylightUI quest title slots

Enable **DaylightUI** and **DaylightUI_Quests** 2.6.1 or later. The Quests module must be displaying its own tracker. Connect controls plugin activation. Core owns the secure buttons, actions, tooltips and focus marks.

**Client preview** · WoW Forever, Retail. The [manifest](../tools/product.json) pins the tested interface numbers. Verify the host in game before release.

[DaylightUI_Quests 3.1](https://github.com/dayightt/DaylightUI/blob/3f5e4ed3eae155febff8b2123876f86e8819dc7a/DaylightUI_Quests/DaylightUI_Quests.toc) lists 120107 and 16001. Use the matching DaylightUI and Quests module together. Retail tests use 3.1.

## Host contract

| Version reviewed | Evidence |
| --- | --- |
| [2.6.1](https://github.com/dayightt/DaylightUI/tree/cd6df742931bb379a25824679656b58f454d7d7c) | [API 1.22](https://github.com/dayightt/DaylightUI/blob/v2.6.1/Plugins.lua#L35) introduced [quest title slots](https://github.com/dayightt/DaylightUI/blob/v2.6.1/API.md#L1349-L1384). The [mover](https://github.com/dayightt/DaylightUI/blob/v2.6.1/Movers.lua#L1106-L1151) can drag the holder directly. |
| [3.1](https://github.com/dayightt/DaylightUI/tree/3f5e4ed3eae155febff8b2123876f86e8819dc7a) | [API 1.32](https://github.com/dayightt/DaylightUI/blob/v3.1/Plugins.lua#L35) keeps the slot contract. Both TOCs use the two-component version `3.1`. The [mover](https://github.com/dayightt/DaylightUI/blob/v3.1/Movers.lua#L1173-L1211) now moves a handle and repositions the holder as it travels. |

The adapter checks API major 1 and minor 22 or newer and verifies the Quests module and host versions through available client APIs. It calls `DaylightUI.API.For(addonName)` and registers one 16-unit slot named `target`. The `show` callback asks `ctx.HasTarget` for a native action. A quest in state `ready` needs a turn-in action. Eligibility changes call `RefreshQuestSlots()`. Disabling removes the slot and releases event handles with `API.Off`.

## Layout and motion

[Rows.lua](https://github.com/dayightt/DaylightUI/blob/v2.6.1/DaylightUI_Quests/Rows.lua#L274-L304) calls `draw` during painting, before [ReportRows](https://github.com/dayightt/DaylightUI/blob/v2.6.1/DaylightUI_Quests/Tracker.lua#L626-L642) updates `GetQuestRow`. The adapter discards the old identity immediately. A scoped `FrameStyled` listener rechecks the completed mapping in the same frame. `FrameRemoved` retires the matching old binding. A host without listeners gets a single deferred recheck. Every click requires the live public row, slot parent, eligibility and geometry to agree.

The [scroll view](https://github.com/dayightt/DaylightUI/blob/v2.6.1/DaylightUI_Quests/Scroll.lua#L41-L88) moves the child on each glide. The [inner clip](https://github.com/dayightt/DaylightUI/blob/v2.6.1/DaylightUI_Quests/Tracker.lua#L1082-L1116) cuts off rows beneath the pinned header. The adapter measures both in UIParent units, compensates for scroll already reflected in the child and follows row animations, zone drags, holder movement and scale changes. These frame relationships should be rechecked after host updates.

Only a native holder drag uses a temporary local update script. Release, hide, disable and combat stop it. Combat discards all bindings. Recovery requests fresh draws before returning any rows. At most 32 visible descriptors cross the boundary, with no host tables or frame references.

## Verification

Run `python -m pytest -q tests/test_adapter.py` with Lupa and Lua 5.1. In Forever, check both scroll edges, pinned headers, glides, moving a zone, moving and scaling the entire tracker, toggling the Quests module and changing quests during combat. Confirm the first post-combat click, focus mark and tooltip match the visible title. Live timing, input and taint require client checks.
