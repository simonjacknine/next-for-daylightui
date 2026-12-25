local addonName, NS = ...
local Tracker = {}
NS.Tracker = Tracker

local active, driver
local installed = setmetatable({}, {__mode="k"})
local function object(v)
    return NS.Readable(v) and type(v) == "table"
end

local function callable(v)
    return NS.Readable(v) and type(v) == "function"
end

local function visible(frame)
    if not object(frame) then return false end
    local shown = frame:IsVisible()
    return NS.Readable(shown) and shown == true
end

local function parent(frame)
    if object(frame) and frame ~= UIParent and callable(frame.GetParent) then
        local p = frame:GetParent()
        if object(p) and p ~= UIParent then return p end
    end
end

local function supported(version)
    if not NS.Readable(version) or type(version) ~= "string" then return false end
    local a,b,c = version:match("^v?(%d+)%.(%d+)%.(%d+)$")
    if not a then a,b = version:match("^v?(%d+)%.(%d+)$") end
    if not a then return false end
    a,b,c = tonumber(a),tonumber(b),tonumber(c or "0")
    return a > 2 or (a == 2 and (b > 6 or (b == 6 and c >= 1)))
end

local function probe()
    if not object(_G.DaylightUI) then return end
    local api = _G.DaylightUI.API
    if not object(api) or not NS.Integer(api.major,1,1) or not NS.Integer(api.minor,22)
        or not callable(api.For) or not callable(api.GetQuestRow) then return end
    -- The public API exists even when the optional Quests module is absent.
    local addons = C_AddOns
    local loaded = addons and addons.IsAddOnLoaded or IsAddOnLoaded
    local metadata = addons and addons.GetAddOnMetadata or GetAddOnMetadata
    if callable(loaded) then
        local loading, ready = loaded("DaylightUI_Quests")
        if not NS.Readable(loading) or not NS.Readable(ready)
            or not (ready == true or (ready == nil and loading == true)) then return end
    end
    if callable(metadata) then
        if not supported(metadata("DaylightUI_Quests","Version")) or not supported(metadata("DaylightUI","Version")) then
            return
        end
    end
    local view = api.For(addonName)
    if object(view) and callable(view.AddQuestSlot) and callable(view.RemoveQuestSlot)
        and callable(view.RefreshQuestSlots) then return api, view end
end

function Tracker.IsAvailable()
    local ok, api = pcall(probe)
    return ok and api ~= nil
end

local function live(state)
    return state ~= nil and state == active and not state.combat and not InCombatLockdown()
        and object(_G.DaylightUI) and NS.Readable(_G.DaylightUI.API) and state.api == _G.DaylightUI.API
end

local function sync(state)
    if live(state) then state.ctx.SyncRows() end
end

local function watchScreen(state)
    if not callable(CreateFrame) then return end
    driver = driver or CreateFrame("Frame", nil, UIParent)
    driver:SetScript("OnEvent", function() sync(state) end)
    driver:RegisterEvent("UI_SCALE_CHANGED")
    driver:RegisterEvent("DISPLAY_SIZE_CHANGED")
end

local function stopDrag(state)
    if state.drag then
        state.drag = nil
        driver:SetScript("OnUpdate", nil)
    end
end

-- Native movement does not report intermediate SetPoint calls.
local function startDrag(holder)
    local state = active
    if not live(state) or not state.watching[holder] or state.drag then return end
    local function step()
        if state.drag ~= step then return end
        if not live(state) then stopDrag(state); return end
        local held = not IsMouseButtonDown or IsMouseButtonDown("LeftButton")
        if not NS.Readable(held) or not held or not visible(holder) then stopDrag(state) end
        sync(state)
    end
    state.drag = step
    driver:SetScript("OnUpdate", step)
end

local function changed(frame)
    local state = active
    local watched = state and state.watching[frame]
    if not watched then return end
    -- Daylight resets both points of every row even for unchanged paints.
    if watched ~= true and Tracker.IsCurrent(watched.key, watched.id) then return end
    sync(state)
end

local function finishDrag(holder)
    local state = active
    if not state or not state.watching[holder] then return end
    stopDrag(state)
    sync(state)
end

local function scroll(view, offset)
    local state = active
    if not live(state) or not state.watching[view] then return end
    state.offset = offset
    sync(state)
    state.offset = nil
end

-- Permanent relays hold no activation or quest. Only current frames can publish.
local function watch(state, frame, kind)
    if not frame then return end
    state.watching[frame] = true
    if installed[frame] then return end
    installed[frame] = true
    local function hook(name, fn)
        if callable(hooksecurefunc) and callable(frame[name]) then hooksecurefunc(frame, name, fn) end
    end
    if callable(frame.HookScript) then
        frame:HookScript("OnShow", changed)
        frame:HookScript("OnHide", kind == "holder" and finishDrag or changed)
        frame:HookScript("OnSizeChanged", changed)
        if kind == "view" then frame:HookScript("OnVerticalScroll", scroll) end
    end
    hook("SetPoint", changed)
    hook("SetScale", changed)
    if kind == "holder" then
        hook("StartMoving", startDrag)
        hook("StopMovingOrSizing", finishDrag)
    elseif kind == "view" then
        hook("SetScrollChild", changed)
        hook("SetVerticalScroll", scroll)
    end
end

-- One measurement per viewport per pass. During OnVerticalScroll, the scroll
-- child may already have travelled some or all of the reported distance.
local function bounds(state, slot, areas)
    local view = slot.view
    if not view then return 0, math.huge, 0 end
    local area = areas[view]
    if not area then
        local child = slot.child
        local attached = view:GetScrollChild()
        if not object(attached) or attached ~= child or not visible(view) or not visible(child) then return end
        local scale, childScale = NS.Scale(view), NS.Scale(child)
        local top, bottom, childTop = view:GetTop(), view:GetBottom(), child:GetTop()
        local offset = state.offset
        if offset == nil then offset = view:GetVerticalScroll() end
        if not scale or not childScale or not NS.Number(top) or not NS.Number(bottom)
            or not NS.Number(childTop) or not NS.Number(offset) then return end
        local shift = (top + offset) * scale - childTop * childScale
        top, bottom = top * scale, bottom * scale
        -- The rows' clip is below the pinned header, inside the scroll child.
        if slot.clip then
            local clip = slot.clip
            local edge, ratio = clip:GetTop(), NS.Scale(clip)
            if not visible(clip) or not NS.Number(edge) or not ratio then return end
            top = math.min(top, edge * ratio + shift)
        end
        area = {top=top, bottom=bottom, shift=shift}
        areas[view] = area
    end
    return area.bottom, area.top, area.shift
end

local function measure(state, slot, areas)
    local frame = slot.frame
    if parent(slot.row) ~= (slot.clip or slot.child) or parent(slot.child) ~= slot.view
        or (slot.clip and parent(slot.clip) ~= slot.child) then return end
    if not NS.Integer(slot.id) or not visible(frame) or parent(frame) ~= slot.row
        or not state.ctx.HasTarget(slot.id, slot.ready) then return end
    local row = state.api.GetQuestRow(slot.id)
    if not object(row) or row ~= slot.row then return end
    local x,y,size = NS.Position(frame, 16)
    if not x then return end
    local bottom, top, shift = bounds(state, slot, areas)
    if not bottom then return end
    y = y + shift
    if not NS.InBounds(x,y,size) or size < 8 or size > 64
        or y - size/2 < bottom - 0.001 or y + size/2 > top + 0.001 then return end
    local level, strata = frame:GetFrameLevel(), frame:GetFrameStrata()
    if not NS.Integer(level,0,10000) or not NS.Readable(strata) or type(strata) ~= "string" then return end
    return {rowId=slot.key, questID=slot.id, x=x, y=y, size=size, level=level, strata=strata, turnIn=slot.ready or nil}
end

function Tracker.GetRows()
    local state, rows = active, {}
    if not live(state) then return rows end
    local areas, current = {}, {}
    state.current = nil
    for _, slot in ipairs(state.slots) do
        local ok, r = pcall(measure, state, slot, areas)
        if ok and r then
            rows[#rows+1] = r
            current[r.rowId] = {slot=slot, x=r.x, y=r.y, size=r.size, level=r.level, strata=r.strata}
            if #rows == 32 then break end
        end
    end
    if not live(state) then return {} end
    state.current = current
    return rows
end

function Tracker.IsCurrent(rowId, questID)
    local state = active
    if not live(state) or not state.current or not NS.Readable(rowId) or not NS.Integer(questID) then return false end
    local old = state.current[rowId]
    if not old or old.slot.id ~= questID then return false end
    local ok, r = pcall(measure, state, old.slot, {})
    return ok and r ~= nil and live(state) and r.size == old.size and r.level == old.level
        and r.strata == old.strata and math.abs(r.x-old.x) < 0.001 and math.abs(r.y-old.y) < 0.001
end

local function eligible(state, quest)
    if not live(state) or not object(quest) or not NS.Integer(quest.questID)
        or not NS.Readable(quest.state) then return false end
    return state.ctx.HasTarget(quest.questID, quest.state == "ready") == true
end

local serial = 0
local function bind(state, frame, row)
    local clip = parent(row)
    local child = parent(clip)
    local view = parent(child)
    if child and callable(child.GetScrollChild) then
        view, child, clip = child, clip, nil
    end
    watch(state,frame)
    watch(state,row)
    watch(state,clip)
    watch(state,child)
    watch(state,view,"view")
    watch(state,parent(view),"holder")
    serial = serial + 1
    return {frame=frame, row=row, clip=clip, child=child, view=view, key="dui:" .. serial}
end

local function forget(state, slot)
    state.watching[slot.frame] = nil
    state.watching[slot.row] = nil
    state.byFrame[slot.frame] = nil
    for i, current in ipairs(state.slots) do
        if current == slot then table.remove(state.slots, i); break end
    end
end

-- draw runs during paint. GetQuestRow may still identify the old occupant
-- until ReportRows finishes. The first FrameStyled sees the complete map.
local function settled(state)
    if not live(state) or not state.pending then return end
    state.pending = nil
    sync(state)
end

local function draw(state, frame, quest)
    if not live(state) or not object(frame) then return end
    local slot = state.byFrame[frame]
    local row = parent(frame)
    local wanted = eligible(state, quest)
    if slot and (row ~= slot.row or not wanted) then
        forget(state, slot)
        slot = nil
    end
    if not row or not wanted then sync(state); return end
    local unchanged = slot and slot.id == quest.questID and slot.ready == (quest.state == "ready")
    if not slot then
        slot = bind(state, frame, row)
        state.byFrame[frame] = slot
        state.watching[frame], state.watching[row] = slot, slot
        state.slots[#state.slots+1] = slot
    end
    slot.id, slot.ready = quest.questID, quest.state == "ready"
    if not state.pending then
        local function finish()
            if state.pending == finish then settled(state) end
        end
        state.pending = finish
        if not state.styled then C_Timer.After(0, finish) end
    end
    if unchanged and Tracker.IsCurrent(slot.key, slot.id) then return end
    state.current = nil
    sync(state)
end

local function listen(state)
    local scope = state.scope
    if not callable(scope.On) or not callable(state.api.Off) then return end
    state.styled = scope.On("FrameStyled", function(kind, row, id, preview)
        if NS.Readable(kind) and kind == "questrow" and NS.Readable(preview) and not preview then settled(state) end
    end)
    state.removed = scope.On("FrameRemoved", function(kind, row, id, preview)
        if not live(state) or not NS.Readable(kind) or kind ~= "questrow" or not NS.Readable(preview)
            or preview or not object(row) or not NS.Integer(id) then return end
        for _, slot in ipairs(state.slots) do
            if slot.row == row and slot.id == id then
                forget(state, slot)
                sync(state)
                break
            end
        end
    end)
end

local function register(state)
    listen(state)
    return state.scope.AddQuestSlot("target", {
        width=16,
        show=function(quest) return eligible(state, quest) end,
        draw=function(frame, quest) draw(state, frame, quest) end,
    })
end

function Tracker.OnEnable(ctx)
    if InCombatLockdown() or not callable(ctx.HasTarget) or not callable(ctx.SyncRows) then return false end
    local ok, api, scope = pcall(probe)
    if not ok or not api then return false end
    local state = {api=api, scope=scope, ctx=ctx, slots={}, byFrame={}, watching={}}
    active = state
    local registered, result = pcall(register, state)
    if not registered or not NS.Readable(result) or result ~= true then
        Tracker.OnDisable()
        return false
    end
    watchScreen(state)
    return true
end

function Tracker.OnDisable()
    local state = active
    active = nil
    if not state then return end
    stopDrag(state)
    if driver then
        driver:UnregisterEvent("UI_SCALE_CHANGED")
        driver:UnregisterEvent("DISPLAY_SIZE_CHANGED")
        driver:SetScript("OnEvent", nil)
    end
    state.pending = nil
    if state.styled then pcall(state.api.Off, state.styled) end
    if state.removed then pcall(state.api.Off, state.removed) end
    pcall(state.scope.RemoveQuestSlot, "target")
end

function Tracker.OnTargetsChanged()
    local state = active
    if not live(state) then return end
    state.current = nil
    state.scope.RefreshQuestSlots()
end

function Tracker.OnCombatStart()
    if not active then return end
    stopDrag(active)
    active.combat, active.current, active.pending = true, nil, nil
    active.slots, active.byFrame, active.watching = {}, {}, {}
end

function Tracker.OnCombatEnd()
    if not active or InCombatLockdown() then return end
    active.combat = nil
    Tracker.OnTargetsChanged()
end
