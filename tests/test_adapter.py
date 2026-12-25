"""Exercise the DaylightUI tracker in Lua 5.1 with synchronous host and Connect callbacks."""
from pathlib import Path

import pytest
from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def lua():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute("""
        NS = {}
        setmetatable(_G, {__index=function(_, key) error("early lookup " .. key) end})
    """)
    for path in ("Common.lua", "Adapter.lua"):
        runtime.execute((ROOT / path).read_text(encoding="utf-8"), "NextDaylightUI", runtime.globals().NS)
    runtime.execute("""
        setmetatable(_G, nil)
        T, secret, combat, held = NS.Tracker, {}, false, true
        function issecretvalue(v) return rawequal(v, secret) end
        function InCombatLockdown() return combat end
        function IsMouseButtonDown() return held end
        function GetBuildInfo() return "1.60.1", "", "", 16001 end
        function hooksecurefunc(f, name, fn)
            local old = assert(f[name])
            f[name] = function(...) old(...); fn(...) end
        end
        timers = {}
        C_Timer = {After=function(_, fn) timers[#timers+1] = fn end}
        function flush()
            local run = timers
            timers = {}
            for _, fn in ipairs(run) do fn() end
        end
        local methods = {}
        function frame(parent)
            return setmetatable({parent=parent, shown=true, hooks={}, level=8, scale=1,
                x=200, y=300, w=16, h=20}, {__index=methods})
        end
        function methods:GetParent() return self.parent end
        function methods:IsVisible()
            if self.shown ~= true then return self.shown end
            return self.parent == nil or self.parent:IsVisible()
        end
        function methods:GetEffectiveScale() return self.scale end
        function methods:GetWidth() return self.w end
        function methods:GetHeight() return self.h end
        function methods:GetCenter() return self.x, self.y end
        function methods:GetLeft() return self.x - self.w/2 end
        function methods:GetTop() return self.y + self.h/2 end
        function methods:GetBottom() return self.y - self.h/2 end
        function methods:GetFrameLevel() return self.level end
        function methods:GetFrameStrata() return "HIGH" end
        function methods:HookScript(event, fn)
            assert(not self.hooks[event], "duplicated hook")
            self.hooks[event] = fn
        end
        function methods:emit(event, ...)
            if self.hooks[event] then self.hooks[event](self, ...) end
        end
        function methods:SetPoint(x,y) self.x,self.y=x,y end
        function methods:SetScale(n) self.scale=n end
        function methods:StartMoving() end
        function methods:StopMovingOrSizing() end
        function CreateFrame(kind, name, parent, template)
            assert(kind == "Frame" and not template)
            driver = {RegisterEvent=function() end, UnregisterEvent=function() end,
                SetScript=function(self,k,fn) self[k]=fn end}
            return driver
        end
        UIParent = frame()
        UIParent.scale, UIParent.w, UIParent.h = 1.25, 800, 600
        holder = frame(UIParent)
        view = frame(holder)
        view.h, view.offset = 100, 0
        content = frame(view)
        content.h, content.y = 400, 150
        function view:GetScrollChild() return content end
        function view:GetVerticalScroll() return self.offset end
        function view:SetVerticalScroll(n)
            self.offset = n
            self:emit("OnVerticalScroll", n)
        end
        eligible, syncs, rows = {[17]=true, [18]=true}, 0, {}
        ctx = {HasTarget=function(id, turnIn)
            assert(type(turnIn) == "boolean")
            return eligible[id] == true and not turnIn
        end, SyncRows=function()
            assert(not combat)
            syncs = syncs + 1
            rows = T.GetRows()
        end}
        function enable()
            assert(T.IsAvailable() == true)
            assert(T.OnEnable(ctx) == true)
        end
        clip = frame(content)
        clip.y, clip.h = 155, 390
        row = frame(clip)
        slot = frame(row)
        visible, callbacks, version, loaded = {}, {}, "2.6.1", true
        C_AddOns = {
            IsAddOnLoaded=function(name) return true, name=="DaylightUI" or loaded end,
            GetAddOnMetadata=function(name, field) assert(field=="Version"); return version end,
        }
        added, removed, refreshed = 0, 0, 0
        scope = {
            AddQuestSlot=function(key, spec)
                assert(key=="target" and spec.width==16)
                provider, added = spec, added+1
                return true
            end,
            RemoveQuestSlot=function(key)
                assert(key=="target")
                provider, removed = nil, removed+1
                return true
            end,
            RefreshQuestSlots=function() refreshed = refreshed + 1; return true end,
            On=function(event, fn)
                assert(not callbacks[event])
                callbacks[event] = fn
                return {event=event}
            end,
        }
        api = {major=1,minor=22,For=function(name) assert(name=="NextDaylightUI"); return scope end,
            Off=function(handle) callbacks[handle.event] = nil end,
            GetQuestRow=function(id) return visible[id] end}
        DaylightUI = {API=api}
        function publish(id)
            visible[id] = row
            provider.draw(slot, {questID=id,state="active"})
        end
    """)
    return runtime


@pytest.mark.parametrize("change", [
    "DaylightUI = nil", "loaded = false", "version = '2.6.0'", "secret = version",
    "api.major = 2", "api.minor = 21", "secret = 22", "secret = api",
    "api.For = error", "api.GetQuestRow = nil", "secret = scope", "scope.RemoveQuestSlot = nil",
    "scope.RefreshQuestSlots = nil", "scope.AddQuestSlot = nil",
])
def test_unavailable_host_cannot_register(lua, change):
    lua.execute(change)
    lua.execute("assert(T.IsAvailable() == false and T.OnEnable(ctx)==false and added==0)")


def test_late_quests_module_3_1_and_eligibility_refresh(lua):
    lua.execute("""
        loaded = false
        assert(T.IsAvailable() == false)
        loaded, version, api.minor = true, "3.1", 32
        enable()
        assert(added==1 and not provider.show({questID=secret}))
        assert(not provider.show({questID=99}))
        eligible[99] = true
        local n = refreshed
        T.OnTargetsChanged()
        assert(refreshed > n and provider.show({questID=99}))
        publish(17)
    """)
    rows = lua.eval("T.GetRows()")
    assert set(rows) == {1}
    assert dict(rows[1]) == dict(rowId=rows[1].rowId, questID=17, x=160, y=240,
                                 size=12.8, level=8, strata="HIGH")


def test_ready_state_asks_for_native_turn_in_only(lua):
    lua.execute("""
        ctx.HasTarget = function(id,ready) return id==17 and ready==true end
        enable()
        assert(not provider.show({questID=17,state="active"}))
        assert(provider.show({questID=17,state="ready"}))
        visible[17] = row
        provider.draw(slot,{questID=17,state="ready"})
        assert(rows[1].turnIn == true)
    """)


def test_draw_precedes_public_lookup_and_old_unit_removal(lua):
    lua.execute("""
        enable()
        provider.draw(slot,{questID=17})
        assert(#rows == 0)
        visible[17] = row
        callbacks.FrameStyled("questrow", row, 17, false)
        assert(rows[1].questID == 17)
        local id = rows[1].rowId
        local facts = {questID=18}
        provider.draw(slot,facts)
        facts.questID = 19
        assert(#rows==0 and not T.IsCurrent(id,17))
        visible[17] = nil
        callbacks.FrameRemoved("questrow", row, 17, false)
        visible[18] = row
        callbacks.FrameStyled("questrow", row, 18, false)
        assert(#rows == 1 and rows[1].questID == 18)
        visible[18] = frame(clip)
        assert(T.IsCurrent(rows[1].rowId,18) == false)
        callbacks.FrameRemoved("questrow",row,18,false)
        assert(#rows == 0)
    """)


def test_pinned_header_zone_animation_and_mover_positions(lua):
    lua.execute("""
        enable(); publish(17)
        slot.y = 335
        row:SetPoint(200, 335)
        assert(rows[1].y == 268)
        clip:SetPoint(200, 130)
        assert(#rows == 0)
        clip:SetPoint(200, 150)
        assert(rows[1].y == 268)
        slot.x = 225
        holder:SetPoint(225, 300)
        assert(rows[1].x == 180)
        slot.x = 300
        row:SetPoint(300, 335)
        assert(rows[1].x == 240)
    """)


def test_disable_removes_slot_listeners_and_ignores_old_draws_and_timers(lua):
    lua.execute("""
        enable(); publish(17)
        holder:StartMoving()
        local tick, old, styled = driver.OnUpdate, provider, callbacks.FrameStyled
        T.OnDisable()
        assert(not driver.OnUpdate and removed==1 and next(callbacks)==nil)
        enable()
        assert(added==2)
        local n = syncs
        assert(old.show({questID=17}) == false)
        old.draw(slot,{questID=17})
        styled("questrow",row,17,false)
        tick(); flush()
        assert(n == syncs and #T.GetRows()==0)
        publish(18)
        assert(#rows == 1 and rows[1].questID == 18)
        DaylightUI.API = {}
        assert(not T.IsCurrent(rows[1].rowId,18) and #T.GetRows()==0)
    """)


def test_combat_ignores_draws_and_requires_another_host_layout(lua):
    lua.execute("""
        enable(); publish(17)
        holder:StartMoving()
        combat = true
        T.OnCombatStart()
        assert(not driver.OnUpdate)
        visible[17] = nil
        publish(18)
        assert(#T.GetRows()==0)
        local n = refreshed
        combat = false
        T.OnCombatEnd()
        flush()
        assert(refreshed > n and #T.GetRows()==0)
        publish(18)
        assert(rows[1].questID==18)
    """)


def test_no_listener_fallback_rechecks_only_the_live_draw(lua):
    lua.execute("""
        scope.On, api.Off = nil, nil
        enable()
        provider.draw(slot, {questID=17})
        visible[17] = row
        flush()
        assert(rows[1].questID==17)
        provider.draw(slot, {questID=18})
        T.OnDisable()
        local n = syncs
        flush()
        assert(syncs == n and #T.GetRows()==0)
    """)


def test_broken_lookup_invalidates_previous_draw_and_click(lua):
    lua.execute("""
        enable(); publish(17)
        local id = rows[1].rowId
        api.GetQuestRow = error
        assert(not T.IsCurrent(id,17) and #T.GetRows()==0)
        api.GetQuestRow = function() return row end
        provider.draw(slot,{questID=secret})
        assert(#T.GetRows()==0)
    """)


def test_visible_rows_are_unique_and_bounded(lua):
    lua.execute("""
        enable()
        for i=1,40 do
            eligible[i], visible[i] = true, frame(clip)
            local f = frame(visible[i])
            provider.draw(f,{questID=i})
        end
        assert(#rows == 32)
        local seen = {}
        for _, r in ipairs(rows) do assert(not seen[r.rowId]); seen[r.rowId] = true end
    """)


@pytest.mark.parametrize("result", ["return false", "error('failed')"])
def test_failed_registration_retires_any_retained_callbacks(lua, result):
    lua.execute("scope.AddQuestSlot = function(k,s) retained=s; " + result + " end")
    lua.execute("""
        assert(T.OnEnable(ctx)==false)
        retained.draw(slot,{questID=17})
        assert(not retained.show({questID=17}) and next(callbacks)==nil and syncs==0)
    """)


def test_scroll_before_and_after_child_motion_and_both_clip_edges(lua):
    lua.execute("""
        enable(); publish(17)
        view:SetVerticalScroll(20)
        assert(#rows == 1 and rows[1].y == 256)
        slot.y, content.y = 320, 170
        view:emit("OnVerticalScroll", 20)
        assert(rows[1].y == 256)
        view:SetVerticalScroll(43)
        assert(#rows == 0)
        view:SetVerticalScroll(8)
        assert(math.abs(rows[1].y - 246.4) < 0.001)
        slot.y = 277
        view:SetVerticalScroll(0)
        assert(#rows == 0)
        slot.y, content.y = 300, 150
        view:SetVerticalScroll(0)
        assert(rows[1].y == 240)
        flush(); flush()
        assert(rows[1].y == 240)
    """)


def test_native_drag_intermediate_positions_scale_hide_and_release(lua):
    lua.execute("""
        enable(); publish(17)
        local id = rows[1].rowId
        holder:StartMoving()
        local tick = assert(driver.OnUpdate)
        slot.x = 250
        tick()
        assert(rows[1].x == 200 and T.IsCurrent(id,17) == true)
        slot.x = 275
        tick()
        assert(rows[1].x == 220)
        holder:StopMovingOrSizing()
        assert(not driver.OnUpdate)
        slot.scale = 1.125
        holder:SetScale(1.125)
        assert(rows[1].x == 247.5 and rows[1].size == 14.4)
        slot.scale = 1
        holder:SetScale(1)
        holder:StartMoving()
        held = false
        driver.OnUpdate()
        assert(not driver.OnUpdate)
        held = true
        holder:StartMoving()
        holder.shown = false
        holder:emit("OnHide")
        assert(not driver.OnUpdate and #rows == 0)
        holder.shown = true
        holder:emit("OnShow")
        assert(#rows == 1)
        slot.shown = false
        slot:emit("OnHide")
        assert(#rows == 0 and T.IsCurrent(id,17) == false)
        slot.shown = true
        slot:emit("OnShow")
        assert(#rows == 1)
    """)


def test_fresh_descriptors_and_live_click_checks(lua):
    lua.execute("""
        enable(); publish(17)
        local id = rows[1].rowId
        local copy = T.GetRows()
        assert(copy ~= rows and copy[1] ~= rows[1])
        copy[1].x = 0
        assert(T.IsCurrent(id,17) == true and T.IsCurrent(id,18) == false)
        slot.x = 220
        assert(T.IsCurrent(id,17) == false)
        slot.x, slot.level = 200, 10
        assert(T.IsCurrent(id,17) == false)
        slot.level, slot.y = 8, 0
        assert(#T.GetRows() == 0)
        slot.y = 300
        assert(#T.GetRows() == 1)
        eligible[17] = nil
        assert(T.IsCurrent(id,17) == false and #T.GetRows() == 0)
    """)


@pytest.mark.parametrize("change", [
    "secret = slot", "secret = 17", "secret = slot.level", "secret = slot.scale",
    "secret = 'HIGH'", "slot.shown = secret", "slot.level = 0/0", "slot.scale = math.huge",
    "slot.GetEffectiveScale = error", "slot.x = 0/0", "slot.h = 0", "slot.x = 9999",
    "view.GetScrollChild = function() return frame(view) end",
])
def test_unreadable_malformed_or_detached_slot_fails_closed(lua, change):
    lua.execute("enable(); publish(17); id = rows[1].rowId")
    lua.execute(change)
    lua.execute("assert(T.IsCurrent(id,17) == false and #T.GetRows() == 0)")


def test_parent_scale_events_remeasure_and_do_not_outlive_activation(lua):
    lua.execute("""
        enable(); publish(17)
        local event = assert(driver.OnEvent)
        UIParent.scale = 1
        event(driver,"UI_SCALE_CHANGED")
        assert(rows[1].x==200 and rows[1].y==300 and rows[1].size==16)
        UIParent.w = 180
        event(driver,"DISPLAY_SIZE_CHANGED")
        assert(#rows==0)
        T.OnDisable()
        local n = syncs
        event(driver,"UI_SCALE_CHANGED")
        assert(n==syncs)
    """)


def test_changing_row_containers_invalidates_old_geometry(lua):
    lua.execute("""
        enable(); publish(17)
        row.parent = frame(UIParent)
        assert(not T.IsCurrent(rows[1].rowId,17) and #T.GetRows()==0)
    """)


def test_removed_row_hooks_cannot_refresh_a_replacement(lua):
    lua.execute("""
        enable(); publish(17)
        local old = row
        visible[17] = nil
        callbacks.FrameRemoved("questrow",row,17,false)
        row = frame(clip)
        slot = frame(row)
        publish(18)
        local n = syncs
        old:SetPoint(140,310)
        assert(syncs == n)
    """)


def test_unchanged_paint_pass_rechecks_once_after_all_rows_are_mapped(lua):
    lua.execute("""
        enable()
        local slots = {}
        for i=1,20 do
            eligible[i], visible[i] = true, frame(clip)
            slots[i] = frame(visible[i])
            provider.draw(slots[i], {questID=i})
        end
        callbacks.FrameStyled("questrow",visible[1],1,false)
        local n = syncs
        for i,f in ipairs(slots) do
            f:SetPoint(200,300)
            provider.draw(f,{questID=i})
            f.parent:SetPoint(200,300)
        end
        for i,r in ipairs(visible) do callbacks.FrameStyled("questrow",r,i,false) end
        assert(#rows==20 and syncs-n == 1)
    """)
