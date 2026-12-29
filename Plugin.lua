local _, NS = ...
local api = _G.NextConnectAPI
if type(api) ~= "table" or api.apiMajor ~= 1 or type(api.RegisterPlugin) ~= "function" then return end

local id, handle = "jacknine.next.daylightui"
function NS.HostReady()
    local state = handle and api.GetPluginStatus(id)
    if not state or state.state ~= "WAITING_UPSTREAM" then return false end
    api.Invalidate(handle, "host_ready")
    return true
end

handle = api.RegisterPlugin({
    id=id, logicalSourceId="tracker:daylightui", title="DaylightUI",
    version="1.0.0", apiMajor=1, minApiMinor=0,
    upstream={"DaylightUI_Quests", "DaylightUI"}, interfaces={16001, 120107}, capabilities={"trackerOverlay"},
}, NS.Tracker)
